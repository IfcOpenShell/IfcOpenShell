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
from copy import deepcopy
from decimal import Context, Decimal
from pathlib import Path

import ifcopenshell as ios

# import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation

# import ifcopenshell.util.shape
import meshlane
import numpy as np
from jinja2 import Environment, FileSystemLoader

from . import ca2ifc
from .connectivity import (
    FreeConnectionsError,
    check_gaps,
    coupling_split_points,
    line_stretches,
    model_tolerance,
    partial_line_relations,
)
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

# Combined loads are summed exactly (two 17-digit factors give at most 34 digits).
_EXACT = Context(prec=60)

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


class Ifc2CAError(Exception):
    pass


# The acceleration of a load case's self-weight, in m/s2, as ifc2ca reads every value in SI (units.py). IFC states
# none; this is the value engineering codes use.
GRAVITY = 9.81


# The section values a curve member's profile gives Code_Aster (SECTION = 'GENERALE'), as Pset_ProfileMechanical
# names them.
SECTION_PROPERTIES = ("CrossSectionArea", "MomentOfInertiaY", "MomentOfInertiaZ", "TorsionalConstantX")


def _is_rectangle(profile: dict) -> bool:
    """A solid or hollow rectangle profile of an area, which Code_Aster takes by its dimensions (SECTION =
    'RECTANGLE')."""
    return profile["type"] in ("IfcRectangleProfileDef", "IfcRectangleHollowProfileDef") and (
        profile["ProfileType"] == "AREA"
    )


def _shape_section(profile: dict) -> dict | None:
    """The section values of a parsed profile from its dimensions, for the shapes ifc2ca has a formula for: an
    I-shape, without its fillets. None for another shape."""
    if profile["type"] != "IfcIShapeProfileDef":
        return None
    tf, tw = profile["FlangeThickness"], profile["WebThickness"]
    h, b = profile["OverallDepth"], profile["OverallWidth"]
    return {
        "CrossSectionArea": b * h - (b - tw) * (h - 2 * tf),
        "MomentOfInertiaY": b * (h**3) / 12 - (b - tw) * ((h - 2 * tf) ** 3) / 12,
        "MomentOfInertiaZ": (2 * tf) * (b**3) / 12 + (h - 2 * tf) * (tw**3) / 12,
        "TorsionalConstantX": 1 / 3 * ((h - tf) * (tw**3) + 2 * b * (tf**3)),
    }


def _profile_area(profile: dict) -> float | None:
    """The area of a parsed profile as the command file writes its section: its section's CrossSectionArea, or the
    area of a solid or hollow rectangle; None for a profile that gives neither."""
    section = profile.get("section") or {}
    if section.get("CrossSectionArea") is not None:
        return float(section["CrossSectionArea"])
    if profile["type"] == "IfcRectangleProfileDef" and profile["ProfileType"] == "AREA":
        return float(profile["XDim"] * profile["YDim"])
    if profile["type"] == "IfcRectangleHollowProfileDef" and profile["ProfileType"] == "AREA":
        x, y, t = profile["XDim"], profile["YDim"], profile["WallThickness"]
        return float(x * y - (x - 2 * t) * (y - 2 * t))
    return None


def is_load_case(group: ios.entity_instance) -> bool:
    """A load group with PredefinedType LOAD_CASE: an IfcStructuralLoadCase, or a plain IfcStructuralLoadGroup,
    which IFC also allows to be a load case."""
    return group.is_a("IfcStructuralLoadGroup") and group.PredefinedType == "LOAD_CASE"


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
    fixed_conditions = {
        "Vertex": dict(zip(["dx", "dy", "dz", "drx", "dry", "drz"], [True, True, True, True, True, True])),
        "Edge": dict(zip(["dx", "dy", "dz", "drx", "dry", "drz"], [True, True, True, True, True, True])),
        "Face": dict(zip(["dx", "dy", "dz"], [True, True, True])),
    }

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

    def _get_placement(self, placement: ios.entity_instance | None) -> np.ndarray:
        """The matrix of a placement, with its origin in metres."""
        matrix = np.array(get_placement(placement), dtype=float)
        matrix[:3, 3] = self.units.read(matrix[:3, 3].tolist(), "LENGTHUNIT")
        return matrix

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
        return ifcopenshell.util.representation.get_context(self.file, "Model", "Reference", "GRAPH_VIEW")

    def _get_topology_representation(self, item: ios.entity_instance):
        # Older exports put the topology in the top level Model context rather than in a GRAPH_VIEW subcontext.
        context = self.get_context()
        if context is not None:
            representation = ifcopenshell.util.representation.get_representation(item, context)
            if representation is not None:
                return representation
        representations = item.Representation.Representations if item.Representation else []
        topology = [r for r in representations if r.RepresentationType in ("Vertex", "Edge", "Face")]
        if not topology:
            raise Ifc2CAError(f"No topology representation found for {self.get_ref_id(item)}")
        return topology[0]

    def _resolve_mapped_representation(self, representation: ios.entity_instance):
        # A mapped topology is read from its source representation, with the mapping applied to its points.
        if representation.RepresentationType != "MappedRepresentation":
            return representation, None
        mapped_item = representation.Items[0]
        source = mapped_item.MappingSource.MappedRepresentation
        if source.RepresentationType not in ("Vertex", "Edge"):
            raise Ifc2CAError(f"Unsupported mapped representation type: {source.RepresentationType!r}")
        return source, ifcopenshell.util.placement.get_mappeditem_transformation(mapped_item)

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
            actions = [
                item
                for item in ifcopenshell.util.element.get_grouped_by(load_group)
                if item.is_a("IfcStructuralAction")
            ]
            return actions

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
        if action.HasAssignments is None:
            return None
        groups = [item.RelatingGroup for item in action.HasAssignments]
        load_groups = [g for g in groups if g.is_a("IfcStructuralLoadGroup") and g.PredefinedType == "LOAD_GROUP"]
        if len(load_groups):
            return load_groups[0]
        load_cases = [g for g in groups if is_load_case(g)]
        if len(load_cases):
            return load_cases[0]
        return None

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
            load_groups = [
                item
                for item in ifcopenshell.util.element.get_grouped_by(load_case)
                if (item.is_a("IfcStructuralLoadGroup") and item.PredefinedType == "LOAD_GROUP")
            ]
            return load_groups

        if model is not None:
            load_group_set = set()
            for load_case in self.get_load_cases(model):
                load_groups = set(
                    [
                        item
                        for item in ifcopenshell.util.element.get_grouped_by(load_case)
                        if (item.is_a("IfcStructuralLoadGroup") and item.PredefinedType == "LOAD_GROUP")
                    ]
                )
                load_group_set = load_group_set.union(load_groups)
            load_groups = list(load_group_set)
            load_groups.sort(key=lambda x: x.id())

            return load_groups

        return [item for item in self.file.by_type("IfcStructuralLoadGroup") if item.PredefinedType == "LOAD_GROUP"]

    ## functions related to load cases and load combinations
    def get_load_cases(self, model: ios.entity_instance | None = None, load_group: ios.entity_instance | None = None):
        if model is not None:
            load_case_set = set(self.get_analysis_load_cases(model))
            for comb in self.get_load_combinations(model):
                load_cases = set(
                    [item for item in ifcopenshell.util.element.get_grouped_by(comb) if is_load_case(item)]
                )
                load_case_set = load_case_set.union(load_cases)
            load_cases = list(load_case_set)
            load_cases.sort(key=lambda x: x.id())

            return load_cases

        if load_group is not None:
            if load_group.HasAssignments is None:
                return []
            load_cases = [item.RelatingGroup for item in load_group.HasAssignments if is_load_case(item.RelatingGroup)]
            return load_cases

        return [item for item in self.file.by_type("IfcStructuralLoadGroup") if is_load_case(item)]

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
        return [
            rel for rel in self.file.by_type("IfcRelAssignsToGroup") if rel.RelatingGroup.id() == load_combination.id()
        ]

    def get_analysis_load_cases(self, model: ios.entity_instance):
        if model.LoadedBy is None:
            return []
        return [item for item in model.LoadedBy if is_load_case(item)]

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
        return f"{entity.is_a()}|{entity.id()}"

    def _get_curve_placement(self, item: ios.entity_instance, start, end) -> np.ndarray:
        """Local axes of a curve member or connection: x along its edge, z the component of its Axis
        normal to x, and y completing a right-handed system."""
        x = np.subtract(end, start, dtype=float)
        x /= np.linalg.norm(x)
        axis = np.array(item.Axis.DirectionRatios, dtype=float)
        z = axis - np.dot(axis, x) * x
        if np.linalg.norm(z) <= 1e-9 * np.linalg.norm(axis):
            raise Ifc2CAError(f"The Axis of {self.get_ref_id(item)} is parallel to its edge")
        z /= np.linalg.norm(z)
        placement = np.eye(4)
        placement[:3, 0], placement[:3, 1], placement[:3, 2], placement[:3, 3] = x, np.cross(z, x), z, start
        return placement

    def parse_transformation_matrix(self, matrix: np.ndarray):
        x_axis = np.array([v[0] for v in matrix][:3], dtype=float)
        y_axis = np.array([v[1] for v in matrix][:3], dtype=float)
        z_axis = np.array([v[2] for v in matrix][:3], dtype=float)

        origin = np.array([v[3] for v in matrix][:3], dtype=float)
        orientation = np.array([x_axis, y_axis, z_axis])

        return origin, orientation

    def parse_representation(self, representation: ios.entity_instance, transform: np.ndarray | None = None):
        repr_item = representation.Items[0]
        if representation.RepresentationType == "Vertex":
            geometry = repr_item.VertexGeometry.Coordinates

        elif representation.RepresentationType == "Edge":
            geometry = [
                repr_item.EdgeStart.VertexGeometry.Coordinates,
                repr_item.EdgeEnd.VertexGeometry.Coordinates,
            ]

        elif representation.RepresentationType == "Face":
            geometry = [x.EdgeStart.VertexGeometry.Coordinates for x in repr_item.Bounds[0].Bound.EdgeList]

        else:
            raise Ifc2CAError(f"Unsupported representation type: {representation.RepresentationType!r}")

        if transform is not None:
            points = [geometry] if representation.RepresentationType == "Vertex" else geometry
            points = [tuple(float(v) for v in (transform @ np.array([*point, 1.0]))[:3]) for point in points]
            geometry = points[0] if representation.RepresentationType == "Vertex" else points
        return self.units.read(geometry, "LENGTHUNIT")

    def parse_material(self, material: ios.entity_instance):
        data = material.get_info()
        data["ref_id"] = self.get_ref_id(material)

        psets = self.units.property_sets(material)
        properties = dict()
        for _, pset_properties in psets.items():
            properties |= pset_properties
        if len(properties):
            data["properties"] = properties
            del data["properties"]["id"]
            data["psets"] = list(psets.keys())

            if ("PoissonRatio" not in data["properties"]) and (data["type"] == "IfcMaterial"):
                if "ShearModulus" in data["properties"]:
                    PoissonRatio = data["properties"]["YoungModulus"] / 2.0 / data["properties"]["ShearModulus"] - 1
                else:
                    PoissonRatio = 0.0
                data["properties"]["PoissonRatio"] = PoissonRatio
        else:
            data["properties"] = None

        return data

    def parse_profile(self, profile: ios.entity_instance):
        data = self.units.attributes(profile)
        data["ref_id"] = self.get_ref_id(profile)

        psets = self.units.property_sets(profile)
        properties = dict()
        for _, pset_properties in psets.items():
            properties |= pset_properties
        properties.pop("id", None)
        data["properties"] = properties or None
        data["psets"] = list(psets.keys())

        # The section values: those its properties state, and the rest from its shape where ifc2ca has a formula.
        # A profile that states none is a rectangle (given by its dimensions) or takes its shape's values alone.
        # A value left missing is refused before any file is written (_check_member_data).
        stated = {key: properties[key] for key in SECTION_PROPERTIES if properties.get(key) is not None}
        shape = _shape_section(data)
        if stated:
            data["section"] = (shape or {}) | stated
            data["section_filled"] = [key for key in SECTION_PROPERTIES if key not in stated and shape]
        elif shape is not None:
            data["section"] = shape
            data["section_filled"] = []
        else:
            data["section"] = None
            data["section_filled"] = []

        return data

    def parse_applied_condition(
        self, condition: ios.entity_instance, geometry_type: str, should_fix_condition: bool = False
    ):
        if condition is None:
            if should_fix_condition:
                return self.fixed_conditions[geometry_type]
            else:
                return None

        # An unset stiffness is free (None) on a connection's own condition, and rigid on a relation's
        # (should_fix_condition), as a relation that states no condition is. A stiffness is read in SI by its
        # measure type; True or False as it is.
        unset = True if should_fix_condition else None
        value = lambda v: unset if v is None else self.units.measure(v.wrappedValue, v.is_a())

        if geometry_type == "Vertex":
            return {
                "dx": value(condition.TranslationalStiffnessX),
                "dy": value(condition.TranslationalStiffnessY),
                "dz": value(condition.TranslationalStiffnessZ),
                "drx": value(condition.RotationalStiffnessX),
                "dry": value(condition.RotationalStiffnessY),
                "drz": value(condition.RotationalStiffnessZ),
            }

        if geometry_type == "Edge":
            return {
                "dx": value(condition.TranslationalStiffnessByLengthX),
                "dy": value(condition.TranslationalStiffnessByLengthY),
                "dz": value(condition.TranslationalStiffnessByLengthZ),
                "drx": value(condition.RotationalStiffnessByLengthX),
                "dry": value(condition.RotationalStiffnessByLengthY),
                "drz": value(condition.RotationalStiffnessByLengthZ),
            }

        if geometry_type == "Face":
            return {
                "dx": value(condition.TranslationalStiffnessByAreaX),
                "dy": value(condition.TranslationalStiffnessByAreaY),
                "dz": value(condition.TranslationalStiffnessByAreaZ),
            }

    def parse_member(self, member: ios.entity_instance):
        data = self.units.attributes(member)

        data["ObjectType"] = ifcopenshell.util.element.get_predefined_type(member)
        data["ref_id"] = self.get_ref_id(member)
        representation, transform = self._resolve_mapped_representation(self._get_topology_representation(member))
        repr_item = representation.Items[0]
        data["geometry_type"] = representation.RepresentationType
        data["geometry"] = self.parse_representation(representation, transform)

        if member.is_a("IfcStructuralCurveMember"):
            placement = self._get_curve_placement(member, data["geometry"][0], data["geometry"][1])

        elif member.is_a("IfcStructuralSurfaceMember"):
            placement = self._get_placement(repr_item.FaceSurface.Position)

        else:
            assert False, member

        origin, orientation = self.parse_transformation_matrix(placement)
        data["origin"] = origin
        data["orientation"] = orientation
        if member.is_a("IfcStructuralSurfaceMember") and not repr_item.SameSense:
            data["orientation"] *= -1

        # A member without what the analysis needs gets None here, and is refused by name (_check_member_data).
        materialset = ifcopenshell.util.element.get_material(member, should_skip_usage=True)
        if member.is_a() == "IfcStructuralCurveMember":
            data["material"] = data["profile"] = None
            if materialset is not None and materialset.is_a("IfcMaterial"):
                data["material"] = materialset
            elif materialset is not None and materialset.is_a("IfcMaterialProfileSet") and materialset.MaterialProfiles:
                data["material"] = materialset.MaterialProfiles[0].Material
                data["profile"] = materialset.MaterialProfiles[0].Profile
        elif member.is_a() == "IfcStructuralSurfaceMember":
            data["material"] = None
            if materialset is not None and materialset.is_a("IfcMaterial"):
                data["material"] = materialset
            elif materialset is not None and materialset.is_a("IfcMaterialLayerSet") and materialset.MaterialLayers:
                data["material"] = materialset.MaterialLayers[0].Material
        data["material_set"] = materialset
        data["products"] = []

        if member.HasAssignments:
            productAssignments = [s for s in member.HasAssignments if s.is_a("IfcRelAssignsToProduct")]
            if productAssignments:
                data["products"] = [product.get_info() for product in [p.RelatingProduct for p in productAssignments]]

        return data

    def parse_connection(self, connection: ios.entity_instance):
        data = self.units.attributes(connection)

        data["ObjectType"] = ifcopenshell.util.element.get_predefined_type(connection)
        data["ref_id"] = self.get_ref_id(connection)
        representation, transform = self._resolve_mapped_representation(self._get_topology_representation(connection))
        repr_item = representation.Items[0]
        data["geometry_type"] = representation.RepresentationType
        data["geometry"] = self.parse_representation(representation, transform)

        if connection.is_a("IfcStructuralPointConnection"):
            if connection.ConditionCoordinateSystem is not None:
                placement = self._get_placement(connection.ConditionCoordinateSystem)
            else:
                placement = np.eye(4)
                for i, v in enumerate(placement[:3]):
                    v[3] = data["geometry"][i]

        elif connection.is_a("IfcStructuralCurveConnection"):
            placement = self._get_curve_placement(connection, data["geometry"][0], data["geometry"][1])

        elif connection.is_a("IfcStructuralSurfaceConnection"):
            placement = self._get_placement(repr_item.FaceSurface.Position)

        else:
            assert False, connection

        origin, orientation = self.parse_transformation_matrix(placement)
        data["origin"] = origin
        data["orientation"] = orientation
        if connection.is_a("IfcStructuralSurfaceConnection") and not repr_item.SameSense:
            data["orientation"] *= -1

        data["appliedCondition"] = self.parse_applied_condition(connection.AppliedCondition, data["geometry_type"])
        return data

    def parse_member_connections(self, member: dict, connections: list[dict]):
        ifc_member = self.file.by_id(member["id"])
        by_id = {c["id"]: c for c in connections}
        rels = [rel for rel in ifc_member.ConnectedBy if rel.RelatedStructuralConnection.id() in by_id]

        data = [dict() for _ in rels]
        for i, rel in enumerate(rels):
            data[i]["ref_id"] = self.get_ref_id(rel)
            data[i]["related_connection"] = self.get_ref_id(rel.RelatedStructuralConnection)
            data[i]["relating_member"] = self.get_ref_id(rel.RelatingStructuralMember)

            connection = by_id[rel.RelatedStructuralConnection.id()]

            if rel.ConditionCoordinateSystem is None:
                data[i]["orientation"] = member["orientation"]
            else:
                placement = self._get_placement(rel.ConditionCoordinateSystem)
                _, orientation = self.parse_transformation_matrix(placement)
                data[i]["orientation"] = member["orientation"].dot(orientation)

            conn_repr, _ = self._resolve_mapped_representation(
                self._get_topology_representation(rel.RelatedStructuralConnection)
            )
            data[i]["geometry_type"] = conn_repr.RepresentationType
            data[i]["appliedCondition"] = self.parse_applied_condition(
                rel.AppliedCondition, data[i]["geometry_type"], should_fix_condition=True
            )

            if rel.is_a("IfcRelConnectsWithEccentricity") and rel.RelatedStructuralConnection.is_a(
                "IfcStructuralPointConnection"
            ):
                point_on_member = self.units.attribute(rel.ConnectionConstraint.PointOnRelatingElement, "Coordinates")
                member_length = float(np.linalg.norm(np.array(member["geometry"][0]) - np.array(member["geometry"][1])))
                x_local = min(max(0.0, point_on_member[0]), member_length)
                point_on_member = (
                    np.array(member["geometry"][0])
                    + (np.array(member["geometry"][1]) - np.array(member["geometry"][0])) * x_local / member_length
                )
                data[i]["eccentricity"] = {
                    "point_on_member": point_on_member,
                    "point_on_connection": connection["geometry"],
                }
            else:
                data[i]["eccentricity"] = (
                    self.units.info(rel.ConnectionConstraint) if rel.is_a("IfcRelConnectsWithEccentricity") else None
                )

        return data

    def parse_item_loads(
        self,
        item: dict,
        load_group_ids: list[int],
        load_cases: list[ios.entity_instance],
    ):
        ifc_item = self.file.by_id(item["id"])
        actions = self.get_actions(item=ifc_item, load_group_ids=load_group_ids)
        if not len(actions):
            return None

        if item["geometry_type"] in ["Vertex", "Edge"]:
            data = {
                "actions": [],
                "loadGroups": [],
                "loadsLC": {
                    "FX": np.array([0.0 for _ in load_cases]),
                    "FY": np.array([0.0 for _ in load_cases]),
                    "FZ": np.array([0.0 for _ in load_cases]),
                    "MX": np.array([0.0 for _ in load_cases]),
                    "MY": np.array([0.0 for _ in load_cases]),
                    "MZ": np.array([0.0 for _ in load_cases]),
                },
                "loadsCOMB": {
                    "FX": None,
                    "FY": None,
                    "FZ": None,
                    "MX": None,
                    "MY": None,
                    "MZ": None,
                },
            }
        elif item["geometry_type"] == "Face":
            data = {
                "actions": [],
                "loadGroups": [],
                "loadsLC": {
                    "FX": np.array([0.0 for _ in load_cases]),
                    "FY": np.array([0.0 for _ in load_cases]),
                    "FZ": np.array([0.0 for _ in load_cases]),
                },
                "loadsCOMB": {
                    "FX": None,
                    "FY": None,
                    "FZ": None,
                },
            }

        else:
            assert False, item["geometry_type"]

        unread = [action for action in actions if action.AppliedLoad.is_a("IfcStructuralLoadConfiguration")]
        if unread:
            logger.warning(
                "Actions %s on %s apply an IfcStructuralLoadConfiguration, which ifc2ca does not read yet, "
                "and are skipped",
                [self.get_ref_id(action) for action in unread],
                item["ref_id"],
            )
            actions = [action for action in actions if action not in unread]
            if not actions:
                return None
        for action in actions:
            self._refuse_unsupported_action(item, action)
        for action in actions:
            self._add_action_loads(item, action, data, load_cases)

        loadsLC = deepcopy(data["loadsLC"])
        loadsCOMB = deepcopy(data["loadsCOMB"])
        for key, load in data["loadsLC"].items():
            if np.max(np.abs(load)) == 0.0:
                del loadsLC[key]
                del loadsCOMB[key]
        if len(loadsLC) == 0:
            logger.warning(
                "Actions %s for item %s not accounted for in the load assignments",
                [self.get_ref_id(action) for action in actions],
                item["ref_id"],
            )
            return None
        else:
            data["loadsLC"] = loadsLC
            data["loadsCOMB"] = loadsCOMB

        return data

    def _refuse_unsupported_action(self, item: dict, action: ios.entity_instance):
        """ifc2ca applies each load over the whole of the item it acts on, and reads point loads on point
        connections only. A point action on a member, or an action with geometry of its own, raises Ifc2CAError
        naming the action, the item and what to change."""
        where = (
            f"{self.get_ref_id(action).replace('|', ' #')} '{action.Name or ''}' on "
            f"{item['ref_id'].replace('|', ' #')} '{item.get('Name') or ''}'"
        )
        if action.is_a("IfcStructuralPointAction") and item["geometry_type"] != "Vertex":
            raise Ifc2CAError(
                f"{where}: a point load on a member is not supported. Put it on an IfcStructuralPointConnection "
                "at its point, joined to the member."
            )
        if action.Representation is not None:
            raise Ifc2CAError(
                f"{where}: a load with geometry of its own is not supported; ifc2ca applies a load over the whole of "
                "its item. Remove its geometry to load the whole item, or split the item where the load acts."
            )

    def _add_action_loads(
        self,
        item: dict,
        action: ios.entity_instance,
        data: dict,
        load_cases: list[ios.entity_instance],
    ):
        load_group = self.get_load_group(action)
        if is_load_case(load_group):
            # An action grouped directly into its load case, whose coefficient is applied below.
            load_group_coeff = 1.0
            active_load_case_ids = [load_group.id()]
        else:
            load_group_coeff = 1.0 if load_group.Coefficient is None else load_group.Coefficient
            active_load_case_ids = [lc.id() for lc in self.get_load_cases(load_group=load_group)]
        load = action.AppliedLoad
        si = self.units.attributes(load)

        data["actions"].append(action.get_info() | {"AppliedLoad": si})
        if item["geometry_type"] in ["Vertex", "Edge"]:
            force_projection_coeff, moment_projection_coeff = None, None
            if action.is_a("IfcStructuralPointAction") and load.is_a("IfcStructuralLoadSingleForce"):
                FX = tempFX = si["ForceX"] if si["ForceX"] is not None else 0.0
                FY = tempFY = si["ForceY"] if si["ForceY"] is not None else 0.0
                FZ = tempFZ = si["ForceZ"] if si["ForceZ"] is not None else 0.0
                MX = tempMX = si["MomentX"] if si["MomentX"] is not None else 0.0
                MY = tempMY = si["MomentY"] if si["MomentY"] is not None else 0.0
                MZ = tempMZ = si["MomentZ"] if si["MomentZ"] is not None else 0.0
                force_projection_coeff = 1.0
                moment_projection_coeff = 1.0
                if action.GlobalOrLocal == "LOCAL_COORDS":
                    # adjust for global/local
                    FX = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 0])
                    FY = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 1])
                    FZ = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 2])
                    MX = np.array([tempMX, tempMY, tempMZ]).dot(item["orientation"][:, 0])
                    MY = np.array([tempMX, tempMY, tempMZ]).dot(item["orientation"][:, 1])
                    MZ = np.array([tempMX, tempMY, tempMZ]).dot(item["orientation"][:, 2])

            elif action.is_a("IfcStructuralLinearAction") and load.is_a("IfcStructuralLoadLinearForce"):
                FX = tempFX = si["LinearForceX"] if si["LinearForceX"] is not None else 0.0
                FY = tempFY = si["LinearForceY"] if si["LinearForceY"] is not None else 0.0
                FZ = tempFZ = si["LinearForceZ"] if si["LinearForceZ"] is not None else 0.0
                MX = tempMX = si["LinearMomentX"] if si["LinearMomentX"] is not None else 0.0
                MY = tempMY = si["LinearMomentY"] if si["LinearMomentY"] is not None else 0.0
                MZ = tempMZ = si["LinearMomentZ"] if si["LinearMomentZ"] is not None else 0.0
                if action.GlobalOrLocal == "LOCAL_COORDS":
                    # adjust for global/local and projected/true
                    FX = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 0])
                    FY = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 1])
                    FZ = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 2])
                    MX = np.array([tempMX, tempMY, tempMZ]).dot(item["orientation"][:, 0])
                    MY = np.array([tempMX, tempMY, tempMZ]).dot(item["orientation"][:, 1])
                    MZ = np.array([tempMX, tempMY, tempMZ]).dot(item["orientation"][:, 2])
                    force_projection_coeff = 1.0
                    moment_projection_coeff = 1.0
                else:
                    if action.ProjectedOrTrue == "PROJECTED_LENGTH":
                        # A load per length of the member projected along the load acts on L sin(angle between
                        # the load and the member), so per true length it is scaled by that sine. The clamp keeps
                        # a load along the member, whose cosine can exceed 1 by rounding, at zero.
                        if force_length := np.linalg.norm(np.array([FX, FY, FZ])):
                            unit_force = np.array([FX, FY, FZ]) / force_length
                            cosine = unit_force.dot(item["orientation"][0])
                            force_projection_coeff = np.sqrt(max(0.0, 1 - cosine * cosine))
                            assert force_projection_coeff >= 0, f"{force_projection_coeff}"
                        else:
                            force_projection_coeff = 1.0

                        if moment_length := np.linalg.norm(np.array([MX, MY, MZ])):
                            unit_moment = np.array([MX, MY, MZ]) / moment_length
                            cosine = unit_moment.dot(item["orientation"][0])
                            moment_projection_coeff = np.sqrt(max(0.0, 1 - cosine * cosine))
                            assert moment_projection_coeff >= 0, f"{moment_projection_coeff}"
                        else:
                            moment_projection_coeff = 1.0
                    else:
                        force_projection_coeff = 1.0
                        moment_projection_coeff = 1.0

            else:
                assert False, action

            for iLC, load_case in enumerate(load_cases):
                if load_case.id() in active_load_case_ids:
                    assert force_projection_coeff is not None and moment_projection_coeff is not None
                    load_case_coeff = 1.0 if load_case.Coefficient is None else load_case.Coefficient
                    data["loadGroups"].append(load_group.Name)
                    data["loadsLC"]["FX"][iLC] += FX * load_group_coeff * load_case_coeff * force_projection_coeff
                    data["loadsLC"]["FY"][iLC] += FY * load_group_coeff * load_case_coeff * force_projection_coeff
                    data["loadsLC"]["FZ"][iLC] += FZ * load_group_coeff * load_case_coeff * force_projection_coeff
                    data["loadsLC"]["MX"][iLC] += MX * load_group_coeff * load_case_coeff * moment_projection_coeff
                    data["loadsLC"]["MY"][iLC] += MY * load_group_coeff * load_case_coeff * moment_projection_coeff
                    data["loadsLC"]["MZ"][iLC] += MZ * load_group_coeff * load_case_coeff * moment_projection_coeff

        elif item["geometry_type"] == "Face":
            if action.is_a("IfcStructuralSurfaceAction") and load.is_a("IfcStructuralLoadPlanarForce"):
                FX = tempFX = si["PlanarForceX"] if si["PlanarForceX"] is not None else 0.0
                FY = tempFY = si["PlanarForceY"] if si["PlanarForceY"] is not None else 0.0
                FZ = tempFZ = si["PlanarForceZ"] if si["PlanarForceZ"] is not None else 0.0
                if action.GlobalOrLocal == "LOCAL_COORDS":
                    # adjust for global/local and projected/true
                    FX = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 0])
                    FY = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 1])
                    FZ = np.array([tempFX, tempFY, tempFZ]).dot(item["orientation"][:, 2])
                    force_projection_coeff = 1.0
                else:
                    if action.ProjectedOrTrue == "PROJECTED_LENGTH":
                        # A load per area of the surface projected along the load acts on A |cos(angle between the
                        # load and the surface's normal)|.
                        if force_length := np.linalg.norm(np.array([FX, FY, FZ])):
                            unit_force = np.array([FX, FY, FZ]) / force_length
                            force_projection_coeff = abs(unit_force.dot(item["orientation"][2]))
                            assert force_projection_coeff >= 0, f"{force_projection_coeff}"
                        else:
                            force_projection_coeff = 1.0
                    else:
                        force_projection_coeff = 1.0

            else:
                assert False, action

            for iLC, load_case in enumerate(load_cases):
                if load_case.id() in active_load_case_ids:
                    load_case_coeff = 1.0 if load_case.Coefficient is None else load_case.Coefficient
                    data["loadGroups"].append(load_group.Name)
                    data["loadsLC"]["FX"][iLC] += FX * load_group_coeff * load_case_coeff * force_projection_coeff
                    data["loadsLC"]["FY"][iLC] += FY * load_group_coeff * load_case_coeff * force_projection_coeff
                    data["loadsLC"]["FZ"][iLC] += FZ * load_group_coeff * load_case_coeff * force_projection_coeff

    @staticmethod
    def _self_weight_coefficients(load_case: ios.entity_instance) -> np.ndarray | None:
        """The load case's SelfWeightCoefficients times its coefficient, or None when it states no self-weight."""
        coefficients = getattr(load_case, "SelfWeightCoefficients", None)
        if not coefficients or not any(coefficients):
            return None
        case_coeff = 1.0 if load_case.Coefficient is None else load_case.Coefficient
        return np.array(coefficients, dtype=float) * case_coeff

    def _weight_per_unit(self, member: dict) -> float:
        """The weight of a member per length (a curve member: density times g times its section's area) or per
        area (a surface member: density times g times its thickness), in N/m or N/m2; zero where its material
        states no MassDensity."""
        density = self._density(member["material"])
        if density == 0.0:
            return 0.0
        if member["geometry_type"] == "Edge":
            return density * GRAVITY * _profile_area(self.parse_profile(member["profile"]))
        return density * GRAVITY * member["Thickness"]

    def _density(self, material: ios.entity_instance | None) -> float:
        """The MassDensity a material states, in kg/m3, or 0 where it states none (or the member has no material,
        which only a LOAD_TRANSFER member may lack)."""
        if material is None:
            return 0.0
        psets = self.units.property_sets(material).values()
        return float(next((p["MassDensity"] for p in psets if p.get("MassDensity") is not None), 0.0))

    def _add_self_weight(self, members: list[dict], load_cases: list[ios.entity_instance]):
        """Add the self-weight each load case states (its SelfWeightCoefficients, the share of the weight along
        global x, y and z) to the loads of every member: a force per length along a curve member and a force per
        area over a surface member, in global axes. Code_Aster takes these as the members' other distributed
        loads are taken (FORCE_POUTRE, FORCE_COQUE), where PESANTEUR would add a second distributed load to beams
        that also carry one, which it refuses."""
        coefficients = [self._self_weight_coefficients(load_case) for load_case in load_cases]
        if not any(c is not None for c in coefficients):
            return
        materials = dict.fromkeys(m["material"] for m in members if m["material"] is not None)
        for material in [material for material in materials if not self._density(material)]:
            logger.warning(
                "Material %r states no MassDensity: its members carry no self-weight. Give it a MassDensity if they "
                "should.",
                material.Name,
            )
        for member in members:
            weight = self._weight_per_unit(member)
            if member["loads"] is None:
                keys = ("FX", "FY", "FZ", "MX", "MY", "MZ") if member["geometry_type"] == "Edge" else ("FX", "FY", "FZ")
                member["loads"] = {
                    "actions": [],
                    "loadGroups": [],
                    "loadsLC": {key: np.zeros(len(load_cases)) for key in keys},
                    "loadsCOMB": {key: None for key in keys},
                }
            loads = member["loads"]
            for key in ("FX", "FY", "FZ"):
                if key not in loads["loadsLC"]:
                    loads["loadsLC"][key] = np.zeros(len(load_cases))
                    loads["loadsCOMB"][key] = None
            for iLC, c in enumerate(coefficients):
                if c is None:
                    continue
                for axis, key in enumerate(("FX", "FY", "FZ")):
                    loads["loadsLC"][key][iLC] += weight * c[axis]
            for key in [key for key, load in loads["loadsLC"].items() if np.max(np.abs(load)) == 0.0]:
                del loads["loadsLC"][key]
                del loads["loadsCOMB"][key]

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
        for item in items:
            if item["loads"] is not None:
                for key, _ in item["loads"]["loadsCOMB"].items():
                    item["loads"]["loadsCOMB"][key] = np.array([0.0 for _ in load_combinations])

        for iComb, comb in enumerate(load_combinations):
            comb_factors = self.get_combination_factors(comb, load_case_ids)
            # print(comb_factors)
            for item in items:
                if item["loads"] is None:
                    continue
                for key, load in item["loads"]["loadsLC"].items():
                    item["loads"]["loadsCOMB"][key][iComb] = self._combine(comb_factors, load)

    @staticmethod
    def _combine(factors, values) -> float:
        """Sum of each factor times its value, as the float nearest to the exact sum.

        The sum is exact, in decimal, from the shortest decimal form of each number, so the written value
        does not depend on how the platform sums floating-point numbers.
        """
        total = Decimal(0)
        for factor, value in zip(factors, values):
            total = _EXACT.add(total, _EXACT.multiply(Decimal(repr(float(factor))), Decimal(repr(float(value)))))
        return float(total)

    def get_combination_factors(self, load_combination, load_case_ids: list[int]):
        comb_coeff = 1.0 if load_combination.Coefficient is None else load_combination.Coefficient
        comb_factors = np.array([0.0 for _ in load_case_ids])
        for assignment in self.get_combination_assignments(load_combination):
            for group in assignment.RelatedObjects:
                if group.id() in load_case_ids:
                    iLC = load_case_ids.index(group.id())
                    if assignment.is_a("IfcRelAssignsToGroupByFactor"):
                        comb_factors[iLC] += assignment.Factor * comb_coeff
                    else:
                        comb_factors[iLC] += 1.0 * comb_coeff

        return comb_factors

    def get_load_totals(self, items: list[dict], load_cases: list[ios.entity_instance]) -> list[np.ndarray]:
        """The resultant of each load case as the IFC model states it: forces FX FY FZ and moments MX MY MZ about
        the global origin, in global axes and SI units, read from the IFC apart from the conversion
        (parse_item_loads), so that a load lost or changed between the two shows when they are compared. items are the parsed members and
        connections of the model; actions on other items are not counted, nor actions in no load group or load case.

        A point load counts at its point, a line load as its intensity times the length of its member, or the
        member's length projected along the load where the action says PROJECTED_LENGTH, at the member's middle, and
        a planar load as its intensity times the area of its surface, or its area projected along the load, at the
        surface's centroid. Local loads are turned to global axes with the item's axes."""
        by_id = {item["id"]: item for item in items}
        totals = []
        for load_case in load_cases:
            case_coeff = 1.0 if load_case.Coefficient is None else load_case.Coefficient
            total = np.zeros(6)
            # The actions of the case's load groups, then those grouped directly into the case.
            direct = [
                item
                for rel in load_case.IsGroupedBy or []
                for item in rel.RelatedObjects
                if item.is_a("IfcStructuralAction")
            ]
            groups = [
                (
                    self.get_actions(load_group=load_group),
                    1.0 if load_group.Coefficient is None else load_group.Coefficient,
                )
                for load_group in self.get_load_groups(load_case=load_case)
            ] + [(direct, 1.0)]
            for actions, group_coeff in groups:
                for action in actions:
                    rels = action.AssignedToStructuralItem
                    item = by_id.get(rels[0].RelatingElement.id()) if rels else None
                    if item is None:
                        continue
                    resultant = self._action_resultant(action, item)
                    if resultant is None:
                        logger.warning("Load conversion: %s is not counted in the IFC totals", self.get_ref_id(action))
                        continue
                    total += case_coeff * group_coeff * resultant
            coefficients = self._self_weight_coefficients(load_case)
            if coefficients is not None:
                for item in items:
                    if item["type"] in ("IfcStructuralCurveMember", "IfcStructuralSurfaceMember"):
                        total += self._self_weight_resultant(item, coefficients)
            totals.append(total)
        return totals

    def _self_weight_resultant(self, member: dict, coefficients: np.ndarray) -> np.ndarray:
        """The self-weight of one member as the IFC states it: its weight per length or area times its length or
        area, along the coefficients, at its middle or centroid; force and moment about the global origin."""
        geometry = np.asarray(member["geometry"], dtype=float)
        if member["geometry_type"] == "Edge":
            size = float(np.linalg.norm(geometry[1] - geometry[0]))
            where = geometry.mean(axis=0)
        else:
            first = geometry[0]
            fan = [np.cross(a - first, b - first) / 2 for a, b in zip(geometry[1:-1], geometry[2:])]
            area_vector = np.sum(fan, axis=0)
            size = float(np.linalg.norm(area_vector))
            normal = area_vector / size
            weights = [float(t @ normal) for t in fan]
            centres = [(first + a + b) / 3 for a, b in zip(geometry[1:-1], geometry[2:])]
            where = sum(w * c for w, c in zip(weights, centres)) / sum(weights)
        force = self._weight_per_unit(member) * size * coefficients
        return np.concatenate([force, np.cross(where, force)])

    def get_combination_totals(self, load_combination: ios.entity_instance, load_cases, case_totals) -> np.ndarray:
        """The resultant of a load combination: its load cases' totals by their factors and its coefficient."""
        coeff = 1.0 if load_combination.Coefficient is None else load_combination.Coefficient
        total = np.zeros(6)
        for rel in load_combination.IsGroupedBy or []:
            factor = rel.Factor if rel.is_a("IfcRelAssignsToGroupByFactor") else 1.0
            for case in rel.RelatedObjects:
                if case in load_cases:
                    total += coeff * factor * case_totals[load_cases.index(case)]
        return total

    def _action_resultant(self, action: ios.entity_instance, item: dict) -> np.ndarray | None:
        """The force and the moment about the global origin of one action, or None for a load not counted."""
        load = action.AppliedLoad
        axes = np.asarray(item["orientation"], dtype=float)  # rows: the item's x, y and z in global axes
        local = action.GlobalOrLocal == "LOCAL_COORDS"
        projected = getattr(action, "ProjectedOrTrue", None) == "PROJECTED_LENGTH" and not local

        si = self.units.attributes(load)

        def vector(names):
            values = np.array([si.get(name) or 0.0 for name in names], dtype=float)
            return axes.T @ values if local else values

        def across(direction, unit):
            """The share of a length or area seen from the direction of a load: sin for a line, |cos| for a plane."""
            length = np.linalg.norm(direction)
            return 1.0 if length == 0.0 else unit(direction / length)

        geometry = np.asarray(item["geometry"], dtype=float)
        if load.is_a("IfcStructuralLoadSingleForce") and action.is_a("IfcStructuralPointAction"):
            # A point action on a member is refused before the totals are read (_refuse_unsupported_action).
            if item["geometry_type"] != "Vertex":
                return None
            force, moment = vector(("ForceX", "ForceY", "ForceZ")), vector(("MomentX", "MomentY", "MomentZ"))
            where = geometry
        elif load.is_a("IfcStructuralLoadLinearForce") and item["geometry_type"] == "Edge":
            force = vector(("LinearForceX", "LinearForceY", "LinearForceZ"))
            moment = vector(("LinearMomentX", "LinearMomentY", "LinearMomentZ"))
            edge = geometry[1] - geometry[0]
            length = float(np.linalg.norm(edge))
            tangent = edge / length

            def sine(unit):
                return float(np.sqrt(max(0.0, 1.0 - float(unit @ tangent) ** 2)))

            force = force * length * (across(force, sine) if projected else 1.0)
            moment = moment * length * (across(moment, sine) if projected else 1.0)
            where = geometry.mean(axis=0)
        elif load.is_a("IfcStructuralLoadPlanarForce") and item["geometry_type"] == "Face":
            force = vector(("PlanarForceX", "PlanarForceY", "PlanarForceZ"))
            moment = np.zeros(3)
            # A planar polygon: its vector area, and its centroid from a fan of triangles.
            first = geometry[0]
            fan = [np.cross(a - first, b - first) / 2 for a, b in zip(geometry[1:-1], geometry[2:])]
            area_vector = np.sum(fan, axis=0)
            area = float(np.linalg.norm(area_vector))
            normal = area_vector / area
            weights = [float(t @ normal) for t in fan]
            centres = [(first + a + b) / 3 for a, b in zip(geometry[1:-1], geometry[2:])]
            where = sum(w * c for w, c in zip(weights, centres)) / sum(weights)
            force = force * area * (across(force, lambda unit: abs(float(unit @ normal))) if projected else 1.0)
        else:
            return None
        return np.concatenate([force, moment + np.cross(where, force)])

    def _check_shared_placement(self, model: ios.entity_instance, shared: np.ndarray):
        """IFC4 asks every structural item of an analysis model to use the model's SharedPlacement, so that the
        items' topology shares one frame, and ifc2ca reads the topology in that frame. Items placed otherwise
        raise Ifc2CAError, naming them and where they are placed. Without a SharedPlacement the frame is the
        identity, which every item's placement is then compared with. Placements are compared, and shown, in the
        file's length unit."""
        items = list(self.get_members(model=model)) + list(self.get_connections(model=model))
        placements = [get_placement(item.ObjectPlacement) for item in items]
        scale = max([1.0, *[float(np.abs(p[:3, 3]).max()) for p in [shared, *placements]]])
        lines = []
        for item, placement in zip(items, placements):
            if np.allclose(placement[:3, :3], shared[:3, :3], rtol=0.0, atol=1e-9) and np.allclose(
                placement[:3, 3], shared[:3, 3], rtol=0.0, atol=1e-9 * scale
            ):
                continue
            at = ", ".join(f"{float(v):.6g}" for v in placement[:3, 3])
            lines.append(
                f"{self.get_ref_id(item).replace('|', ' #')} '{item.Name or ''}', placed at ({at}) "
                f"{self.units.symbol('LENGTHUNIT')}"
            )
        if lines:
            where = "its SharedPlacement" if model.SharedPlacement else "the identity, as it has no SharedPlacement"
            raise Ifc2CAError(
                "\n".join(
                    [
                        f"{len(lines)} structural item(s) are not placed where the analysis model places its items, "
                        f"{where}. IFC asks every item of a model to use the model's SharedPlacement, so that their "
                        "topology shares one frame. Give these the model's placement, with their topology written "
                        "in it:",
                        *lines,
                    ]
                )
            )

    def _check_member_data(self, members: list[dict]):
        """The analysis needs, for every member, a material that states a YoungModulus; for a curve member, a
        profile whose section ifc2ca can write; for a surface member, a Thickness above zero. Members without them
        raise Ifc2CAError before any file is written, naming them, their material or their profile. A LOAD_TRANSFER
        surface member is left out, as it needs neither. A section value a profile's properties leave out and its
        shape gives is logged as a warning."""
        lines, materials, profiles = [], {}, {}
        for member in members:
            if member["ObjectType"] == "LOAD_TRANSFER":
                continue
            where = f"{member['ref_id'].replace('|', ' #')} '{member.get('Name') or ''}'"
            materialset, material = member["material_set"], member["material"]
            curve = member["geometry_type"] == "Edge"
            if materialset is None:
                lines.append(f"{where}: it has no material")
            elif curve and materialset.is_a("IfcMaterial"):
                lines.append(
                    f"{where}: its material is an IfcMaterial, which gives no section. Give it an "
                    "IfcMaterialProfileSet with a material and a profile"
                )
            elif curve and not materialset.is_a("IfcMaterialProfileSet"):
                lines.append(
                    f"{where}: its material is an {materialset.is_a()}. Give it an IfcMaterialProfileSet with a "
                    "material and a profile"
                )
            elif not curve and not materialset.is_a("IfcMaterial") and not materialset.is_a("IfcMaterialLayerSet"):
                lines.append(f"{where}: its material is an {materialset.is_a()}. Give it an IfcMaterial")
            else:
                if material is None:
                    lines.append(f"{where}: its {materialset.is_a()} states no material")
                else:
                    materials.setdefault(material, []).append(where)
                if curve and member["profile"] is None:
                    lines.append(f"{where}: its IfcMaterialProfileSet states no profile")
                elif curve:
                    profiles.setdefault(member["profile"], []).append(where)
            if not curve and member["Thickness"] is None:
                lines.append(f"{where}: its Thickness is unset")
            elif not curve and member["Thickness"] <= 0.0:
                thickness = self.units.shown(member["Thickness"], "LENGTHUNIT")
                lines.append(f"{where}: its Thickness is {thickness}, where it must be above zero")

        def used_by(names):
            return f"used by {', '.join(names[:3])}" + (f" and {len(names) - 3} more" if len(names) > 3 else "")

        for material, names in materials.items():
            psets = ifcopenshell.util.element.get_psets(material).values()
            if not any(p.get("YoungModulus") is not None for p in psets):
                lines.append(f"material {material.Name!r}, {used_by(names)}: it states no YoungModulus")
        for profile, names in profiles.items():
            parsed = self.parse_profile(profile)
            name = f"profile {profile.ProfileName!r} ({profile.is_a()}), {used_by(names)}"
            section = parsed["section"]
            if section is None and not _is_rectangle(parsed):
                lines.append(
                    f"{name}: ifc2ca has no formula for its shape. Give it a Pset_ProfileMechanical with "
                    f"{', '.join(SECTION_PROPERTIES)}"
                )
            elif section is not None and (missing := [key for key in SECTION_PROPERTIES if key not in section]):
                lines.append(
                    f"{name}: its properties state no {', '.join(missing)}, and ifc2ca has no formula for its shape "
                    "to give them. Add them to its Pset_ProfileMechanical"
                )
            elif parsed["section_filled"]:
                logger.warning(
                    "%s: its properties state no %s, taken from its dimensions",
                    name,
                    ", ".join(parsed["section_filled"]),
                )
        if lines:
            raise Ifc2CAError(
                "\n".join(
                    [
                        f"{len(lines)} item(s) lack what the analysis needs: a material with a YoungModulus for "
                        "every member, a section for every curve member and a thickness above zero for every "
                        "surface member:",
                        *lines,
                    ]
                )
            )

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
        origin, orientation = self.parse_transformation_matrix(self._get_placement(model.SharedPlacement))
        data["model"]["origin"] = origin
        data["model"]["orientation"] = orientation
        data["length_unit"] = {"symbol": self.units.symbol("LENGTHUNIT"), "metres": self.units.scale("LENGTHUNIT")}
        self._check_shared_placement(model, get_placement(model.SharedPlacement))

        # members and connections
        members = [self.parse_member(member) for member in self.get_members(model=model)]
        self._check_member_data(members)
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
        self._add_self_weight(members, load_cases)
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
                if is_load_case(item)
            ]

        data["members"] = members
        data["connections"] = connections
        data["db"] = self._build_db(members)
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
        origin, orientation = self.parse_transformation_matrix(self._get_placement(model.SharedPlacement))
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
        data["db"] = self._build_db(members)

        return json.loads(json.dumps(data, cls=IFC2JSONEncoder))

    def _build_db(self, members: list[dict]) -> dict:
        # Only a LOAD_TRANSFER member may have no material (_check_member_data), and it is left out here.
        members = [item for item in members if item["material"] is not None]
        materials = {item["material"] for item in members}
        materialdb = dict(
            zip(
                [self.get_ref_id(mat) for mat in materials],
                [self.parse_material(mat) for mat in materials],
                strict=True,
            )
        )
        for _, material in materialdb.items():
            material["related_members"] = [
                item["ref_id"] for item in members if material["id"] == item["material"].id()
            ]

        materialsets = {item["material_set"] for item in members}
        materialsetdb = dict(
            zip(
                [self.get_ref_id(mat) for mat in materialsets],
                [self.parse_material(mat) for mat in materialsets],
                strict=True,
            )
        )
        for _, material in materialsetdb.items():
            material["related_members"] = [
                item["ref_id"] for item in members if material["id"] == item["material_set"].id()
            ]

        profiles = {item["profile"] for item in members if item["geometry_type"] == "Edge"}
        profiledb = dict(
            zip(
                [self.get_ref_id(prof) for prof in profiles],
                [self.parse_profile(prof) for prof in profiles],
                strict=True,
            )
        )
        for _, profile in profiledb.items():
            profile["related_members"] = [
                item["ref_id"]
                for item in members
                if (item["geometry_type"] == "Edge" and profile["id"] == item["profile"].id())
            ]

        return {"materials": materialdb, "profiles": profiledb, "material_sets": materialsetdb}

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
            return f"{obj.is_a()}|{obj.id()}"
            # return obj.get_info()
        if isinstance(obj, np.ndarray):
            return obj.tolist()

        # Let the base class default method raise the TypeError
        return json.JSONEncoder.default(self, obj)
