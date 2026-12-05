# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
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

# This file was generated with the assistance of an AI coding tool.

"""Generate the IFC fixtures used by the ifc2ca tests.

Run ``python generate.py`` from this directory after changing this script, and commit the regenerated files.
The tests compare the committed fixtures with a fresh generation.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.group
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.structural
import ifcopenshell.guid

FIXTURES = Path(__file__).parent

# Portal frame in the XZ plane, SI units (m, N, Pa, kg).
SPAN = 6.0
HEIGHT = 4.0
YOUNG_MODULUS = 210.0e9
POISSON_RATIO = 0.3
MASS_DENSITY = 7850.0
BEAM_LINEAR_FORCE_Z = -12000.0  # N/m on the beam, load case "Dead"
KNEE_FORCE_X = 8000.0  # N at the left knee, load case "Wind"
ULS_DEAD_FACTOR = 1.35
ULS_WIND_FACTOR = 1.5


def _si_units(f: ifcopenshell.file) -> None:
    units = [
        f.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE"),
        f.create_entity("IfcSIUnit", UnitType="FORCEUNIT", Name="NEWTON"),
        f.create_entity("IfcSIUnit", UnitType="PRESSUREUNIT", Name="PASCAL"),
        f.create_entity("IfcSIUnit", UnitType="MASSUNIT", Prefix="KILO", Name="GRAM"),
        f.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN"),
    ]
    f.by_type("IfcProject")[0].UnitsInContext = f.create_entity("IfcUnitAssignment", Units=units)


def _topology(f, context, rep_type: str, item):
    rep = f.create_entity(
        "IfcTopologyRepresentation",
        ContextOfItems=context,
        RepresentationIdentifier="Reference",
        RepresentationType=rep_type,
        Items=[item],
    )
    return f.create_entity("IfcProductDefinitionShape", Representations=[rep])


def _placement(f):
    origin = f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    return f.create_entity(
        "IfcLocalPlacement", RelativePlacement=f.create_entity("IfcAxis2Placement3D", Location=origin)
    )


def _sort_sets(f: ifcopenshell.file) -> None:
    # The API fills some SET attributes from Python sets, whose order varies between runs.
    schema = ifcopenshell.ifcopenshell_wrapper.schema_by_name(f.schema)
    for element in f:
        for i, attribute in enumerate(schema.declaration_by_name(element.is_a()).all_attributes()):
            aggregation = attribute.type_of_attribute().as_aggregation_type()
            if aggregation is None or aggregation.type_of_aggregation_string() != "set":
                continue
            value = element[i]
            if value and all(isinstance(v, ifcopenshell.entity_instance) and v.id() for v in value):
                element[i] = sorted(value, key=lambda v: v.id())


def _make_deterministic(f: ifcopenshell.file, name: str) -> None:
    _sort_sets(f)
    namespace = uuid.UUID("2b5f1c0e-6d1b-4f0a-9a57-1f2ca0000000")
    for element in sorted(f.by_type("IfcRoot"), key=lambda e: e.id()):
        element.GlobalId = ifcopenshell.guid.compress(uuid.uuid5(namespace, f"{name}:{element.id()}").hex)
    f.header.file_name.name = f"{name}.ifc"
    f.header.file_name.time_stamp = "2026-01-01T00:00:00"
    f.header.file_name.author = ("",)
    f.header.file_name.organization = ("",)
    f.header.file_name.preprocessor_version = "IfcOpenShell"
    f.header.file_name.originating_system = "ifc2ca test fixture generator"
    f.header.file_name.authorization = ""


def portal_frame() -> ifcopenshell.file:
    f = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="ifc2ca portal frame")
    _si_units(f)
    model_context = ifcopenshell.api.context.add_context(f, context_type="Model")
    reference = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Reference", target_view="GRAPH_VIEW", parent=model_context
    )

    model = ifcopenshell.api.structural.add_structural_analysis_model(f)
    model.Name = "Portal frame"
    model.SharedPlacement = _placement(f)

    # Material and profile
    steel = ifcopenshell.api.material.add_material(f, name="S355", category="steel")
    pset = ifcopenshell.api.pset.add_pset(f, product=steel, name="Pset_MaterialMechanical")
    ifcopenshell.api.pset.edit_pset(
        f, pset=pset, properties={"YoungModulus": YOUNG_MODULUS, "PoissonRatio": POISSON_RATIO}
    )
    pset = ifcopenshell.api.pset.add_pset(f, product=steel, name="Pset_MaterialCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"MassDensity": MASS_DENSITY})
    profile = f.create_entity(
        "IfcIShapeProfileDef",
        ProfileType="AREA",
        ProfileName="IPE300",
        OverallWidth=0.15,
        OverallDepth=0.3,
        WebThickness=0.0071,
        FlangeThickness=0.0107,
    )
    profile_set = ifcopenshell.api.material.add_material_set(f, name="IPE300 S355", set_type="IfcMaterialProfileSet")
    ifcopenshell.api.material.add_profile(f, profile_set=profile_set, material=steel, profile=profile)

    # Nodes: shared vertices for members and connections
    coordinates = {
        "N1": (0.0, 0.0, 0.0),
        "N2": (0.0, 0.0, HEIGHT),
        "N3": (SPAN, 0.0, HEIGHT),
        "N4": (SPAN, 0.0, 0.0),
    }
    vertices = {
        key: f.create_entity("IfcVertexPoint", VertexGeometry=f.create_entity("IfcCartesianPoint", Coordinates=xyz))
        for key, xyz in coordinates.items()
    }

    connections = {}
    for key in coordinates:
        connection = ifcopenshell.api.root.create_entity(f, ifc_class="IfcStructuralPointConnection", name=key)
        connection.ObjectPlacement = _placement(f)
        connection.Representation = _topology(f, reference, "Vertex", vertices[key])
        connections[key] = connection

    members = {}
    for key, start, end, axis in (
        ("C1", "N1", "N2", (0.0, 1.0, 0.0)),
        ("B1", "N2", "N3", (0.0, 0.0, 1.0)),
        ("C2", "N4", "N3", (0.0, 1.0, 0.0)),
    ):
        member = ifcopenshell.api.root.create_entity(
            f, ifc_class="IfcStructuralCurveMember", name=key, predefined_type="RIGID_JOINED_MEMBER"
        )
        member.ObjectPlacement = _placement(f)
        member.Axis = f.create_entity("IfcDirection", DirectionRatios=axis)
        edge = f.create_entity("IfcEdge", EdgeStart=vertices[start], EdgeEnd=vertices[end])
        member.Representation = _topology(f, reference, "Edge", edge)
        ifcopenshell.api.material.assign_material(
            f, products=[member], type="IfcMaterialProfileSet", material=profile_set
        )
        for node in (start, end):
            ifcopenshell.api.structural.add_structural_member_connection(
                f, relating_structural_member=member, related_structural_connection=connections[node]
            )
        members[key] = member

    # The physical beam that member B1 analyses
    beam = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBeam", name="Beam B1")
    ifcopenshell.api.structural.assign_product(f, relating_product=beam, related_object=members["B1"])

    for key in ("N1", "N4"):
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(
            f, name="Fixed", connection=connections[key]
        )
        for attribute in (
            "TranslationalStiffnessX",
            "TranslationalStiffnessY",
            "TranslationalStiffnessZ",
            "RotationalStiffnessX",
            "RotationalStiffnessY",
            "RotationalStiffnessZ",
        ):
            setattr(condition, attribute, f.create_entity("IfcBoolean", True))

    ifcopenshell.api.structural.assign_structural_analysis_model(
        f, products=list(members.values()) + list(connections.values()), structural_analysis_model=model
    )

    # Loads
    dead_group = ifcopenshell.api.structural.add_structural_load_group(
        f, name="Dead loads", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
    )
    wind_group = ifcopenshell.api.structural.add_structural_load_group(
        f, name="Wind loads", action_type="VARIABLE_Q", action_source="WIND_W"
    )

    beam_load = ifcopenshell.api.structural.add_structural_load(
        f, name="Beam line load", ifc_class="IfcStructuralLoadLinearForce"
    )
    beam_load.LinearForceZ = BEAM_LINEAR_FORCE_Z
    beam_action = ifcopenshell.api.structural.add_structural_activity(
        f,
        applied_load=beam_load,
        structural_member=members["B1"],
        ifc_class="IfcStructuralLinearAction",
        predefined_type="CONST",
    )
    beam_action.ProjectedOrTrue = "TRUE_LENGTH"

    knee_load = ifcopenshell.api.structural.add_structural_load(
        f, name="Knee point load", ifc_class="IfcStructuralLoadSingleForce"
    )
    knee_load.ForceX = KNEE_FORCE_X
    knee_action = ifcopenshell.api.structural.add_structural_activity(
        f,
        applied_load=knee_load,
        structural_member=connections["N2"],
        ifc_class="IfcStructuralPointAction",
        predefined_type="NOTDEFINED",
    )

    ifcopenshell.api.group.assign_group(f, products=[beam_action], group=dead_group)
    ifcopenshell.api.group.assign_group(f, products=[knee_action], group=wind_group)

    dead_case = ifcopenshell.api.structural.add_structural_load_case(
        f, name="Dead", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
    )
    wind_case = ifcopenshell.api.structural.add_structural_load_case(
        f, name="Wind", action_type="VARIABLE_Q", action_source="WIND_W"
    )
    ifcopenshell.api.group.assign_group(f, products=[dead_group], group=dead_case)
    ifcopenshell.api.group.assign_group(f, products=[wind_group], group=wind_case)

    uls = ifcopenshell.api.structural.add_structural_load_combination(f, name="ULS", purpose="ULS")
    ifcopenshell.api.structural.assign_structural_load_combination(
        f, load_case=dead_case, load_combination=uls, factor=ULS_DEAD_FACTOR
    )
    ifcopenshell.api.structural.assign_structural_load_combination(
        f, load_case=wind_case, load_combination=uls, factor=ULS_WIND_FACTOR
    )
    model.LoadedBy = [dead_case, wind_case, uls]

    _make_deterministic(f, "portal_frame")
    return f


# Results on the beam B1, in the layout ca2ifc writes: one result group per load case, holding one
# group per result type, holding the reactions. The values are arbitrary; they test the reader.
BEAM_RESULT_LOCATIONS = (0.0, 3.0, 6.0)
BEAM_MOMENT_Y = {"Dead": (-36000.0, 18000.0, -36000.0), "Wind": (12000.0, 0.0, -12000.0)}
BEAM_DISPLACEMENT_Z = {"Dead": (0.0, -0.004, 0.0)}


def _group(f, name, related, object_type=None, for_load_group=None):
    group = f.create_entity(
        "IfcStructuralResultGroup",
        GlobalId=ifcopenshell.guid.new(),
        Name=name,
        ObjectType=object_type,
        TheoryType="FIRST_ORDER_THEORY",
        ResultForLoadGroup=for_load_group,
        IsLinear=True,
    )
    f.create_entity(
        "IfcRelAssignsToGroup", GlobalId=ifcopenshell.guid.new(), RelatedObjects=related, RelatingGroup=group
    )
    return group


def _reaction(f, member, name, values):
    reaction = f.create_entity(
        "IfcStructuralCurveReaction",
        GlobalId=ifcopenshell.guid.new(),
        Name=name,
        GlobalOrLocal="LOCAL_COORDS",
        PredefinedType="DISCRETE",
        AppliedLoad=f.create_entity(
            "IfcStructuralLoadConfiguration",
            Name=name,
            Values=values,
            Locations=[(x,) for x in BEAM_RESULT_LOCATIONS],
        ),
    )
    f.create_entity(
        "IfcRelConnectsStructuralActivity",
        GlobalId=ifcopenshell.guid.new(),
        RelatingElement=member,
        RelatedStructuralActivity=reaction,
    )
    return reaction


def portal_frame_results() -> ifcopenshell.file:
    f = portal_frame()
    model = f.by_type("IfcStructuralAnalysisModel")[0]
    beam = next(m for m in f.by_type("IfcStructuralCurveMember") if m.Name == "B1")
    cases = {case.Name: case for case in f.by_type("IfcStructuralLoadCase")}
    roots = []
    for case_name, moments in BEAM_MOMENT_Y.items():
        name = f"Internal Forces for {case_name} on B1"
        forces = [f.create_entity("IfcStructuralLoadSingleForce", Name=name, MomentY=m) for m in moments]
        groups = [_group(f, f"Internal Forces for {case_name}", [_reaction(f, beam, name, forces)], "INTERNAL_FORCE")]
        if case_name in BEAM_DISPLACEMENT_Z:
            name = f"Global Displacements for {case_name} on B1"
            displacements = [
                f.create_entity("IfcStructuralLoadSingleDisplacement", Name=name, DisplacementZ=dz)
                for dz in BEAM_DISPLACEMENT_Z[case_name]
            ]
            reaction = _reaction(f, beam, name, displacements)
            groups.append(_group(f, f"Global Displacements for {case_name}", [reaction], "GLOBAL_DISPLACEMENT"))
        roots.append(_group(f, f"Results for {case_name}", groups, for_load_group=cases[case_name]))
    model.HasResults = roots
    _make_deterministic(f, "portal_frame_results")
    return f


GENERATORS = {"portal_frame.ifc": portal_frame, "portal_frame_results.ifc": portal_frame_results}


def write_all(directory: Path = FIXTURES) -> list[Path]:
    paths = []
    for filename, generator in GENERATORS.items():
        path = directory / filename
        generator().write(str(path))
        paths.append(path)
    return paths


if __name__ == "__main__":
    for path in write_all():
        print(path)
