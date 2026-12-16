# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2020, 2021, 2023, 2024 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

import ifcopenshell as ios
import ifcopenshell.util.element
import meshlane
import numpy as np
from jinja2 import Environment, FileSystemLoader

from . import ca2ifc, loads, member_data, structural_items
from .connectivity import (
    FreeConnectionsError,
    check_gaps,
    coupling_split_points,
    line_stretches,
    model_tolerance,
    partial_line_relations,
)
from .errors import Ifc2CAError, ref_id
from .placement import get_placement
from .results import (
    EQUILIBRIUM_TOLERANCE,
    FIELDS,
    load_conversion_line,
    load_conversion_rows,
    member_rows,
    reaction_rows,
    solution_equilibrium_line,
    solution_equilibrium_rows,
)
from .scriptCodeAster import CommandFileConstructor
from .units import Units

logger = logging.getLogger(__name__)

# The container image run_code_aster uses by default. Images built with Code_Aster's spack recipe, as this one, put
# the launcher on the PATH only once /opt/activate.sh is sourced and have no entrypoint that sources it, so the
# command in the container sources it where it exists. The names are given in full, with their registry, as podman
# refuses a short name it cannot resolve without asking.
DEFAULT_IMAGE = "docker.io/simvia/code_aster:17.4.22"
# The container image create_mesh runs the Salome script in, when it is asked to run Salome in a container.
DEFAULT_SALOME_IMAGE = "docker.io/simvia/salome:9.16.0"
CONTAINER_ENGINES = ("docker", "podman")
_ACTIVATE = 'if [ -f /opt/activate.sh ]; then . /opt/activate.sh; fi; exec "$@"'
# Where the folder of a model's files is mounted in a container.
_CONTAINER_FOLDER = "/home/aster/shared"


def find_container_engine() -> str:
    """The container engine on the PATH: docker where it is installed, podman where only it is, as on Fedora, and
    docker where neither is found, for its error to name it."""
    for engine in CONTAINER_ENGINES:
        if shutil.which(engine):
            return engine
    return "docker"


def container_command(engine: str | None, folder: os.PathLike | str, image: str, command: list[str]) -> list[str]:
    """The command that runs a command in a container of the image, with the folder mounted and as its working
    directory at /home/aster/shared. Under podman the folder is relabelled for SELinux and the container runs as
    its root, which rootless podman maps to the user, who then owns the files it writes. The images' own user would
    be mapped to none who can write the folder, and --userns=keep-id first copies the image for its mapping, which
    takes long for these. The engine is found with find_container_engine where not given."""
    engine = engine or find_container_engine()
    if engine not in CONTAINER_ENGINES:
        raise ValueError(f"Unknown container engine {engine!r}. Expected one of {', '.join(CONTAINER_ENGINES)}.")
    volume = f"{Path(folder).resolve()}:{_CONTAINER_FOLDER}"
    options = ["--rm"]
    if engine == "podman":
        volume += ":Z"
        options += ["--user", "0:0"]
    options += ["-v", volume, "-w", _CONTAINER_FOLDER]
    return [engine, "run", *options, image, "bash", "-c", _ACTIVATE, "ifc2ca", *command]


__all__ = ["IFC2JSONEncoder", "Ifc2CA", "Ifc2CAError"]


def _run_label(cases: list[str]) -> str:
    """The label of a run of these cases ("LC", "COMB" or both) in its file names: LC, COMB or LC_COMB."""
    return "_".join(cases)


class Ifc2CA:
    file: ifcopenshell.file

    folder_path = None
    salome_path = None
    # A container image to run the Salome script in, in place of a Salome installation.
    salome_image = None
    # docker or podman, for the containers of create_mesh and run_code_aster; found on the PATH where None.
    container_engine = None
    fixed_conditions = structural_items.FIXED_CONDITIONS

    def __init__(self, path: os.PathLike | str | None = None, ifc_file: ios.file | None = None):
        if path is None and ifc_file is None:
            raise ValueError("Either 'path' or 'ifc_file' must be provided.")

        if path:
            self.path = Path(path)
            self.file = ios.open(self.path)
        else:
            self.path = Path(".")

        if ifc_file:
            self.file = ifc_file

        self.folder_path = self.path.parent / f"{self.path.stem}_ifc2ca"
        self.env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"))
        self._units = None

    @property
    def units(self) -> Units:
        """The units of the file, which ifc2ca reads every value from in SI (units.Units). Read again for another
        file, and at the start of each parse_model."""
        if getattr(self, "_units", None) is None or self._units.file is not self.file:
            self._units = Units(self.file)
        return self._units

    def set_salome_path(self, path: os.PathLike | str):
        self.salome_path = path

    def set_salome_image(self, image: str = DEFAULT_SALOME_IMAGE):
        """Run the Salome script of create_mesh in a container of this image, in place of a Salome installation."""
        self.salome_image = image

    # expose GET api functions
    ## functions related to models
    def get_models(self):
        return self.file.by_type("IfcStructuralAnalysisModel")

    def get_model(self, GlobalId: str):
        return self.file.by_guid(GlobalId)

    def get_context(self):
        return structural_items.graph_context(self.file)

    ## functions related to members and connections
    def get_items(self, model: ios.entity_instance | None = None):
        if model is not None:
            return ifcopenshell.util.element.get_grouped_by(model)
        return self.file.by_type("IfcStructuralItem")

    def get_members(self, model: ios.entity_instance | None = None):
        if model is not None:
            return [
                item for item in ifcopenshell.util.element.get_grouped_by(model) if item.is_a("IfcStructuralMember")
            ]
        return self.file.by_type("IfcStructuralMember")

    def get_connections(self, model: ios.entity_instance | None = None):
        if model is not None:
            return [
                item for item in ifcopenshell.util.element.get_grouped_by(model) if item.is_a("IfcStructuralConnection")
            ]
        return self.file.by_type("IfcStructuralConnection")

    ## functions related to loads and load groups
    def get_actions(
        self,
        load_group: ios.entity_instance | None = None,
        item: ios.entity_instance | None = None,
        load_group_ids: list[int] | None = None,
    ):
        if load_group is not None:
            return loads.group_actions(load_group)

        if item is not None:
            actions = [
                action.RelatedStructuralActivity
                for action in item.AssignedStructuralActivity
                if action.RelatedStructuralActivity.is_a("IfcStructuralAction")
            ]
            if load_group_ids is None:
                return actions

            ungrouped = [action for action in actions if self.get_load_group(action) is None]
            if ungrouped:
                logger.warning(
                    "Actions %s are in no load group or load case and are skipped",
                    [self.get_ref_id(a) for a in ungrouped],
                )
            actions = [
                action
                for action in actions
                if action not in ungrouped and self.get_load_group(action).id() in load_group_ids
            ]
            return actions

        return [item for item in self.file.by_type("IfcStructuralAction")]

    def get_load_group(self, action: ios.entity_instance):
        """The load group of an action, or the load case it is grouped into directly, as IFC allows a LOAD_CASE to
        group actions as well as load groups. None if it is in neither."""
        return loads.load_group(action)

    def get_result_group(self, action: ios.entity_instance):
        if action.HasAssignments is None:
            return None
        result_groups = [
            item.RelatingGroup for item in action.HasAssignments if item.RelatingGroup.is_a("IfcStructuralResultGroup")
        ]
        if len(result_groups):
            return result_groups[0]
        return None

    def get_reactions(
        self,
        result_group: ios.entity_instance | None = None,
        item: ios.entity_instance | None = None,
        result_group_ids: list[int] | None = None,
    ):
        if result_group is not None:
            reactions = [
                item
                for item in ifcopenshell.util.element.get_grouped_by(result_group)
                if item.is_a("IfcStructuralReaction")
            ]
            return reactions

        if item is not None:
            reactions = [
                reaction.RelatedStructuralActivity
                for reaction in item.AssignedStructuralActivity
                if reaction.RelatedStructuralActivity.is_a("IfcStructuralReaction")
            ]
            if result_group_ids is None:
                return reactions

            reactions = [reaction for reaction in reactions if self.get_result_group(reaction).id() in result_group_ids]
            return reactions

        return [item for item in self.file.by_type("IfcStructuralReaction")]

    def get_load_groups(self, load_case: ios.entity_instance | None = None, model: ios.entity_instance | None = None):
        if load_case is not None:
            return loads.case_load_groups(load_case)

        if model is not None:
            load_groups = set()
            for load_case in self.get_load_cases(model):
                load_groups |= set(loads.case_load_groups(load_case))
            return sorted(load_groups, key=lambda x: x.id())

        return [item for item in self.file.by_type("IfcStructuralLoadGroup") if item.PredefinedType == "LOAD_GROUP"]

    ## functions related to load cases and load combinations
    def get_load_cases(self, model: ios.entity_instance | None = None, load_group: ios.entity_instance | None = None):
        if model is not None:
            load_cases = set(self.get_analysis_load_cases(model))
            for comb in self.get_load_combinations(model):
                load_cases |= {
                    item for item in ifcopenshell.util.element.get_grouped_by(comb) if loads.is_load_case(item)
                }
            return sorted(load_cases, key=lambda x: x.id())

        if load_group is not None:
            return loads.group_load_cases(load_group)

        return [item for item in self.file.by_type("IfcStructuralLoadGroup") if loads.is_load_case(item)]

    def get_load_combinations(self, model: ios.entity_instance | None = None):
        if model is not None:
            if model.LoadedBy is None:
                return []
            load_groups = [
                item
                for item in model.LoadedBy
                if (item.is_a("IfcStructuralLoadGroup") and item.PredefinedType == "LOAD_COMBINATION")
            ]
            load_groups.sort(key=lambda x: x.id())
            return load_groups

        return [
            item for item in self.file.by_type("IfcStructuralLoadGroup") if item.PredefinedType == "LOAD_COMBINATION"
        ]

    def get_combination_assignments(self, load_combination: ios.entity_instance):
        return loads.combination_assignments(self.file, load_combination)

    def get_analysis_load_cases(self, model: ios.entity_instance):
        if model.LoadedBy is None:
            return []
        return [item for item in model.LoadedBy if loads.is_load_case(item)]

    def get_analysis_cases(self, model: ios.entity_instance):
        if model.LoadedBy is None:
            return []
        return list(model.LoadedBy)

    def get_result_cases(self, model: ios.entity_instance):
        if model.HasResults is None:
            return []
        return list(model.HasResults)

    # expose GET/PARSE api functions
    # functions to convert to json
    def get_ref_id(self, entity: ios.entity_instance):
        return ref_id(entity)

    def parse_transformation_matrix(self, matrix: np.ndarray):
        """The origin and the orientation of a placement matrix (structural_items.origin_and_orientation)."""
        return structural_items.origin_and_orientation(matrix)

    def parse_representation(self, representation: ios.entity_instance, transform: np.ndarray | None = None):
        """The points of a topology in metres (structural_items.parse_representation)."""
        return structural_items.parse_representation(self.units, representation, transform)

    def parse_material(self, material: ios.entity_instance):
        """A material or material set's data, its properties in SI units (member_data.parse_material)."""
        return member_data.parse_material(self.units, material)

    def parse_profile(self, profile: ios.entity_instance):
        """A profile's data in SI units, with its section values (member_data.parse_profile)."""
        return member_data.parse_profile(self.units, profile)

    def parse_applied_condition(
        self, condition: ios.entity_instance, geometry_type: str, should_fix_condition: bool = False
    ):
        """The stiffness of a condition in each direction, in SI units (structural_items.parse_applied_condition)."""
        return structural_items.parse_applied_condition(self.units, condition, geometry_type, should_fix_condition)

    def parse_member(self, member: ios.entity_instance):
        """A member's data, with every value in SI units (structural_items.parse_member)."""
        return structural_items.parse_member(self.file, self.units, member)

    def parse_connection(self, connection: ios.entity_instance):
        """A connection's data, with every value in SI units (structural_items.parse_connection)."""
        return structural_items.parse_connection(self.file, self.units, connection)

    def parse_member_connections(self, member: dict, connections: list[dict]):
        """The relations that join a parsed member to the given connections
        (structural_items.parse_member_connections)."""
        return structural_items.parse_member_connections(self.file, self.units, member, connections)

    def parse_item_loads(
        self,
        item: dict,
        load_group_ids: list[int],
        load_cases: list[ios.entity_instance],
    ):
        """The loads of a member or connection per load case, from its actions in the given load groups or load
        cases (loads.item_loads)."""
        actions = self.get_actions(item=self.file.by_id(item["id"]), load_group_ids=load_group_ids)
        return loads.item_loads(self.units, item, actions, load_cases)

    def parse_item_results(
        self,
        item: dict,
        result_group_ids: list[int],
    ):
        ifc_item = self.file.by_id(item["id"])
        reactions = self.get_reactions(item=ifc_item, result_group_ids=result_group_ids)
        if not len(reactions):
            return None
        else:
            result_groups = [self.get_result_group(r) for r in reactions]
            reactions = [self.units.info(r) for r in reactions]
            for i, r in enumerate(reactions):
                r["result_group"] = result_groups[i].GlobalId
            [self._add_result_type(r, ifc_item.is_a("IfcStructuralMember")) for r in reactions]

        return reactions

    def _add_result_type(self, reaction: dict, to_member: bool):
        if reaction["AppliedLoad"] and reaction["AppliedLoad"]["type"] == "IfcStructuralLoadConfiguration":
            load_types = set([load["type"] for load in reaction["AppliedLoad"]["Values"]])
            if len(load_types) == 1:
                load_type = load_types.pop()
                if load_type == "IfcStructuralLoadSingleDisplacement":
                    reaction["result_type"] = "GLOBAL_DISPLACEMENT"
                elif load_type in ["IfcStructuralLoadSingleForce", "IfcStructuralLoadLinearForce"]:
                    reaction["result_type"] = "INTERNAL_FORCE" if to_member else "REACTION_FORCE"
                return
        reaction["result_type"] = None

    def parse_combination_loads(self, items, load_combinations, load_case_ids):
        """Fill the items' loads per load combination (loads.add_combination_loads)."""
        loads.add_combination_loads(self.file, items, load_combinations, load_case_ids)

    def get_combination_factors(self, load_combination, load_case_ids: list[int]):
        """The factor of each load case in a load combination (loads.combination_factors)."""
        return loads.combination_factors(self.file, load_combination, load_case_ids)

    def get_load_totals(self, items: list[dict], load_cases: list[ios.entity_instance]) -> list[np.ndarray]:
        """The resultant of each load case as the IFC model states it (loads.load_totals)."""
        return loads.load_totals(self.units, items, load_cases)

    def get_combination_totals(self, load_combination: ios.entity_instance, load_cases, case_totals) -> np.ndarray:
        """The resultant of a load combination: its load cases' totals by their factors and its coefficient."""
        return loads.combination_total(load_combination, load_cases, case_totals)

    def parse_model(self, model: ios.entity_instance):
        """The model's data, with every value in SI units (units.py), and the file's length unit under
        "length_unit" for messages."""
        self._units = Units(self.file)
        data = {"model": model.get_info()}

        data["model"]["ObjectType"] = ifcopenshell.util.element.get_predefined_type(model)
        if model.LoadedBy:
            data["model"]["LoadedBy"] = [item.Name for item in model.LoadedBy]
        if model.HasResults:
            data["model"]["HasResults"] = [item.Name for item in model.HasResults]
        data["model"]["ref_id"] = self.get_ref_id(model)
        placement = structural_items.placement_matrix(self.units, model.SharedPlacement)
        origin, orientation = self.parse_transformation_matrix(placement)
        data["model"]["origin"] = origin
        data["model"]["orientation"] = orientation
        data["length_unit"] = {"symbol": self.units.symbol("LENGTHUNIT"), "metres": self.units.scale("LENGTHUNIT")}
        items = list(self.get_members(model=model)) + list(self.get_connections(model=model))
        structural_items.check_shared_placement(self.units, model, items, get_placement(model.SharedPlacement))

        # members and connections
        members = [self.parse_member(member) for member in self.get_members(model=model)]
        member_data.check_member_data(self.units, members)
        connections = [self.parse_connection(connection) for connection in self.get_connections(model=model)]
        for member in members:
            member["connections"] = self.parse_member_connections(member, connections=connections)

        # loads, laod cases and laod combinations
        load_cases = self.get_load_cases(model=model)
        load_case_ids = [load_case.id() for load_case in load_cases]
        load_groups = self.get_load_groups(model=model)
        load_group_ids = [load_group.id() for load_group in load_groups]
        for item in members + connections:
            item["loads"] = self.parse_item_loads(
                item=item,
                # An action counts in its load group, or in its load case when it is grouped there directly.
                load_group_ids=load_group_ids + load_case_ids,
                load_cases=load_cases,
            )
        loads.add_self_weight(self.units, members, load_cases)
        load_combinations = self.get_load_combinations(model=model)
        if len(load_combinations):
            self.parse_combination_loads(members + connections, load_combinations, load_case_ids)

        # The IFC's own load totals, for the load conversion check after a run.
        case_totals = self.get_load_totals(members + connections, load_cases)
        data["load_cases"] = [
            load_case.get_info() | {"ifc_totals": total} for load_case, total in zip(load_cases, case_totals)
        ]
        data["load_combinations"] = [
            load_combination.get_info()
            | {"ifc_totals": self.get_combination_totals(load_combination, load_cases, case_totals)}
            for load_combination in load_combinations
        ]
        for combination in data["load_combinations"]:
            combination["factors"] = self.get_combination_factors(self.file.by_id(combination["id"]), load_case_ids)
            combination["load_cases"] = [
                item.Name
                for item in ifcopenshell.util.element.get_grouped_by(self.file.by_id(combination["id"]))
                if loads.is_load_case(item)
            ]

        data["members"] = members
        data["connections"] = connections
        data["db"] = member_data.build_db(self.units, members)
        if note := self.units.unassigned_note():
            logger.warning(note)

        return json.loads(json.dumps(data, cls=IFC2JSONEncoder))

    # expose CRUD api functions
    # functions for meshes
    def get_meshes(self, model: ios.entity_instance | None = None):
        if model is not None:
            models = [model]
        else:
            models = self.get_models()
        if not self.folder_path.exists():
            return []

        meshes = []
        for model in models:
            for med_file in self.folder_path.glob(f"Model_{model.id()}*.med"):
                meshes.append(
                    {"name": med_file.stem, "structural_model_id": model.id(), "med_path": str(med_file.resolve())}
                )

        return meshes

    def get_mesh_results(self, model: ios.entity_instance, mesh_name: str):
        if not self.folder_path.exists():
            raise Ifc2CAError(f"Output folder does not exist: {self.folder_path}")

        result_files = self.folder_path.glob(f"{mesh_name}_*.rmed")
        results = [
            {
                "name": result_file.stem,
                "structural_model_id": model.id(),
                "med_path": str(result_file.resolve()),
                "scope": result_file.stem[len(mesh_name) + 1 :],
            }
            for result_file in result_files
        ]
        return results

    def create_mesh(self, model, parameters, check_connections: bool = True):
        """Mesh the model with Salome. parameters["mesh_size"] is the target element size in the file's length
        unit, and names the mesh; the mesh itself is in metres, as every value ifc2ca reads (units.py). A
        relationship that joins a member to a connection its topology does not reach raises Ifc2CAError, naming
        them, before any file is written, as Salome cannot find the connection on the member; with
        check_connections False it is logged as a warning and the model is meshed as it is."""
        structural_model_id = model.id()
        # Parsed and checked before anything is written, so that a model ifc2ca refuses leaves no files.
        data = self.parse_model(model)
        try:
            check_gaps(data, check_connections)
        except FreeConnectionsError as error:
            raise Ifc2CAError(str(error)) from error
        if not self.folder_path.exists():
            self.folder_path.mkdir()

        template = self.env.get_template("salome/scriptSalome.jinja")
        split_points = coupling_split_points(data)
        mesh_name = f"Model_{structural_model_id}_v{parameters['mesh_size']}"

        med_path = self.folder_path / f"{mesh_name}.med"
        json_path = self.folder_path / f"Model_{structural_model_id}.json"
        with json_path.open("w") as f:
            json.dump(data, f, indent=4)

        if self.salome_image is not None:
            # In a container the script reads and writes the files where the folder is mounted.
            script_json_path, script_med_path = (f"{_CONTAINER_FOLDER}/{p.name}" for p in (json_path, med_path))
        else:
            script_json_path, script_med_path = str(json_path.resolve()), str(med_path.resolve())
        rendered_script = template.render(
            mesh_size=repr(float(self.units.read(float(parameters["mesh_size"]), "LENGTHUNIT"))),
            json_path=script_json_path,
            med_path=script_med_path,
            mesh_name=mesh_name,
            split_points=json.dumps(split_points),
            stretches=json.dumps(line_stretches(data)),
            partial_lines=json.dumps(partial_line_relations(data)),
            tolerance=repr(model_tolerance(data)),
        )

        # Write the rendered script to the new location
        script_path = self.folder_path / f"ScriptSalome_Model_{structural_model_id}_v{parameters['mesh_size']}.py"
        with open(script_path, "w") as f:
            f.write(rendered_script)

        if self.salome_image is not None:
            command = container_command(
                self.container_engine, self.folder_path, self.salome_image, ["salome", "-t", script_path.name]
            )
        elif self.salome_path is not None:
            command = ["python", Path(self.salome_path), "-t", script_path]
        else:
            logger.warning("Salome path not provided. Mesh operation aborted. Script written to: %s", script_path)
            return {
                "name": mesh_name,
                "structural_model_id": model.id(),
                "script_path": script_path,
            }
        # A mesh left by an earlier run would hide a run that writes none.
        med_path.unlink(missing_ok=True)
        completed = subprocess.run(command)
        if completed.returncode != 0:
            raise Ifc2CAError(f"The Salome run failed with exit status {completed.returncode}.")
        if not med_path.exists():
            raise Ifc2CAError(f"Salome wrote no mesh: {med_path.resolve()} is missing.")
        return {
            "name": mesh_name,
            "structural_model_id": model.id(),
            "med_path": med_path,
        }

    def _get_run_case_labels(self, data, target):
        if target not in ["Any", "LoadCase", "LoadCombination"]:
            raise ValueError(f"Unknown target {target!r}. Expected 'Any', 'LoadCase' or 'LoadCombination'.")
        cases = []
        if target in ["Any", "LoadCase"]:
            if len(data["load_cases"]):
                cases.append("LC")

        if target in ["Any", "LoadCombination"]:
            if len(data["load_combinations"]):
                cases.append("COMB")

        return cases

    def get_run_label(self, mesh, target: str) -> str:
        """The label in the names of a run's files, after the mesh name, and of its command file, after the
        model's: LC, COMB or LC_COMB, from the target and the model's load cases and combinations, as
        run_code_aster names them. Empty when the target has nothing to run."""
        model = self.file.by_id(mesh["structural_model_id"])
        with open(self.folder_path / f"Model_{model.id()}.json", "r") as f:
            data = json.load(f)
        return _run_label(self._get_run_case_labels(data, target))

    def run_code_aster(
        self,
        mesh,
        target: str,
        with_docker: bool = True,
        docker_image: str = DEFAULT_IMAGE,
        launcher: str = "run_aster",
        check_connections: bool = True,
    ):
        """Write the command and export files and run Code_Aster. A relationship that joins a member to a
        connection its topology does not reach raises Ifc2CAError, naming them; with check_connections False it is
        logged as a warning and the model is run as it is. Directions of connection nodes that nothing reaches are
        restrained, with a warning naming them."""
        model = self.file.by_id(mesh["structural_model_id"])
        json_path = self.folder_path / f"Model_{model.id()}.json"

        # Read data from data file
        with open(json_path, "r") as f:
            data = json.load(f)
        cases = self._get_run_case_labels(data, target)
        run_label = _run_label(cases)

        # One command file for the model, which runs on any of its meshes; the export file names the mesh.
        comm_path = self.folder_path / f"Model_{model.id()}_{run_label}.comm"

        constructor = CommandFileConstructor(data)
        try:
            constructor.create_comm(comm_path, cases=cases, check_connections=check_connections)
        except FreeConnectionsError as error:
            raise Ifc2CAError(str(error)) from error

        export_template = self.env.get_template("codeaster/export")
        export_content = export_template.render(
            comm_name=comm_path.name,
            model_name=mesh["name"],
            allocated_memory=7000.0,  # in MBs
            time_limit=900000.0,  # in seconds
            cases=cases,
            run_label=run_label,
        )
        export_path = self.folder_path / f"{mesh['name']}_{run_label}.export"
        with open(export_path, "w") as f:
            f.write(export_content)

        if not with_docker:
            completed = subprocess.run([launcher, export_path.name], cwd=export_path.parent)
        else:
            completed = subprocess.run(
                container_command(self.container_engine, self.folder_path, docker_image, [launcher, export_path.name])
            )
        if completed.returncode != 0:
            mess_path = self.folder_path / f"{mesh['name']}_{run_label}.mess"
            raise Ifc2CAError(
                f"The Code_Aster run failed with exit status {completed.returncode}. "
                f"Its messages, if Code_Aster started, are in {mess_path.resolve()}"
            )
        self._report_checks(mesh, cases, data)
        return {"comm_path": str(comm_path.resolve()), "export_path": str(export_path.resolve())}

    def _report_checks(self, mesh, scopes, data):
        """Log the two checks of each case of a run, the load conversion and the solution equilibrium: a line each
        at INFO, a warning above the tolerance. The results are kept either way."""
        for scope in scopes:
            rmed_path = self.folder_path / f"{mesh['name']}_{scope}.rmed"
            if not rmed_path.exists():
                logger.warning("No result file %s: load conversion and equilibrium not checked", rmed_path)
                continue
            result = meshlane.read(rmed_path, "med")
            equilibrium = solution_equilibrium_rows(result, data, scope, model_tolerance(data))
            conversion = load_conversion_rows(result, data, scope, equilibrium)
            if not conversion:
                logger.warning("No IFC load totals in the model's data: load conversion not checked")
            for rows, describe in ((conversion, load_conversion_line), (equilibrium, solution_equilibrium_line)):
                for row in rows:
                    line = describe(self.units.row(row), self.units.symbol("FORCEUNIT"))
                    if max(row["relative_force"], row["relative_moment"]) > EQUILIBRIUM_TOLERANCE:
                        logger.warning("%s, above %g", line, EQUILIBRIUM_TOLERANCE)
                    else:
                        logger.info(line)

        # except Exception as e:
        #     # print(f"Exception `{e}` raised. Run operation aborted.")
        #     # print(f"The command and export file paths can be found in the return statement.")
        #     return {"Exception": e, "comm_path": comm_path, "export_path": export_path}

    def write_results_to_ifc(self, mesh, target, fields):
        """Write the results of a Code_Aster run into the IFC file, in its units (units.py), and return their
        rows, in the same units."""
        model = self.file.by_id(mesh["structural_model_id"])
        json_path = self.folder_path / f"Model_{model.id()}.json"

        # Read data from data file
        with open(json_path, "r") as f:
            data = json.load(f)
        cases = self._get_run_case_labels(data, target)
        model_name = mesh["name"]

        parsed_data = []
        for case_instant in cases:
            rmed_path = self.folder_path / f"{model_name}_{case_instant}.rmed"

            parsed_data = parsed_data + ca2ifc.results_to_ifc(self.file, model, rmed_path, case_instant, fields, data)
        return parsed_data

    def read_results(self, mesh, target: str, fields) -> list[dict]:
        """The results of a Code_Aster run, read from its MED files and nothing written: one dict per member,
        case and node for "Displacements" and "InternalForces", one per case and support point for "Reactions".
        Values are in the IFC file's units (units.py), the unit of each column given by Units.column_symbols. The
        rows go to csv.DictWriter as they are, and to JSON through results.nested_rows."""
        unknown = set(fields) - set(FIELDS)
        if unknown:
            raise ValueError(f"Unknown result fields {sorted(unknown)}; choose from {FIELDS}")
        model = self.file.by_id(mesh["structural_model_id"])
        with open(self.folder_path / f"Model_{model.id()}.json", "r") as f:
            data = json.load(f)
        rows = []
        for scope in self._get_run_case_labels(data, target):
            rmed_path = self.folder_path / f"{mesh['name']}_{scope}.rmed"
            if not rmed_path.exists():
                raise Ifc2CAError(f"No result file {rmed_path}")
            result = meshlane.read(rmed_path, "med")
            for field in fields:
                if field == "Reactions":
                    rows += reaction_rows(result, data, scope, model_tolerance(data))
                elif field == "SolutionEquilibrium":
                    rows += solution_equilibrium_rows(result, data, scope, model_tolerance(data))
                elif field == "LoadConversion":
                    equilibrium = solution_equilibrium_rows(result, data, scope, model_tolerance(data))
                    rows += load_conversion_rows(result, data, scope, equilibrium)
                else:
                    rows += member_rows(result, data, scope, field)
        return [self.units.row(row) for row in rows]

    def parse_model_results(self, model: ios.entity_instance, result_type: str = "ALL"):
        """The model's results as the IFC file holds them, with every value in SI units, as parse_model reads."""
        self._units = Units(self.file)
        data = {"model": model.get_info()}

        data["model"]["ObjectType"] = ifcopenshell.util.element.get_predefined_type(model)
        if model.LoadedBy:
            data["model"]["LoadedBy"] = [item.Name for item in model.LoadedBy]
        if model.HasResults:
            data["model"]["HasResults"] = [item.Name for item in model.HasResults]
        data["model"]["ref_id"] = self.get_ref_id(model)
        placement = structural_items.placement_matrix(self.units, model.SharedPlacement)
        origin, orientation = self.parse_transformation_matrix(placement)
        data["model"]["origin"] = origin
        data["model"]["orientation"] = orientation

        # members and connections
        members = [self.parse_member(member) for member in self.get_members(model=model)]
        connections = [self.parse_connection(connection) for connection in self.get_connections(model=model)]

        # Results and result groups
        result_cases = self.get_result_cases(model=model)
        data["result_cases"] = [result_case.get_info() for result_case in result_cases]
        result_groups = []
        for iCase, result_case in enumerate(data["result_cases"]):
            result_case["groups"] = [
                item
                for item in ifcopenshell.util.element.get_grouped_by(result_cases[iCase])
                if item.is_a("IfcStructuralResultGroup")
            ]
            result_groups.extend(result_case["groups"])
            result_case["groups"] = [item.get_info() for item in result_case["groups"]]

        if result_type == "ALL":
            result_group_ids = [result_group.id() for result_group in result_groups]
        elif result_type in ["INTERNAL_FORCE", "GLOBAL_DISPLACEMENT"]:
            result_group_ids = [
                result_group.id() for result_group in result_groups if result_group.ObjectType == result_type
            ]
        else:
            raise ValueError(
                f"Unknown result_type {result_type!r}. Expected 'ALL', 'INTERNAL_FORCE', or 'GLOBAL_DISPLACEMENT'."
            )

        for item in members + connections:
            item["results"] = self.parse_item_results(
                item=item,
                result_group_ids=result_group_ids,
            )

        data["members"] = members
        data["connections"] = connections
        data["db"] = member_data.build_db(self.units, members)

        return json.loads(json.dumps(data, cls=IFC2JSONEncoder))

    def save(self):
        self.file.write(self.path)

    def save_as(self, path: os.PathLike | str):
        self.file.write(path)

    def get_info(self):
        models = self.get_models()
        data = dict()
        for model in models:
            info = {
                "number_of_items": len(self.get_items(model)),
                "number_of_members": len(self.get_members(model)),
                "number_of_connections": len(self.get_connections(model)),
                "loads": None,
                "results": None,
            }
            if model.LoadedBy is not None:
                info["loads"] = {
                    "number_of_analysiscases": len(self.get_analysis_cases(model)),
                    "number_of_loadcases": len(self.get_analysis_load_cases(model)),
                    "number_of_loadcombinations": len(self.get_load_combinations(model)),
                }
            if model.HasResults is not None:
                info["results"] = {
                    "number_of_resultcases": len(self.get_result_cases(model)),
                }
            data[self.get_ref_id(model)] = info

        return data

    def toJSON(data):
        return json.dumps(data, indent=4, sort_keys=False, cls=IFC2JSONEncoder)


class IFC2JSONEncoder(json.JSONEncoder):
    def default(self, o):
        obj = o
        # print(type(obj), obj)
        if isinstance(obj, ios.entity_instance):
            return ref_id(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()

        # Let the base class default method raise the TypeError
        return json.JSONEncoder.default(self, obj)
