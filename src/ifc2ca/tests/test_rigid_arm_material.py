# This file was generated with the assistance of an AI coding tool.

import ast

from ifc2ca.scriptCodeAster import CommandFileConstructor

ELASTIC = {"E": 210e9, "NU": 0.3}
MEMBER_MATERIAL = {**ELASTIC, "RHO": 7850.0}


def render_commands(tmp_path, *, eccentricity):
    orientation = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    data = {
        "elements": [
            {
                "ref_id": "beam",
                "geometry_type": "Edge",
                "orientation": orientation,
                "connections": [
                    {
                        "relating_element": "beam",
                        "related_connection": "support",
                        "eccentricity": eccentricity,
                        "orientation": orientation,
                        "appliedCondition": None,
                    }
                ],
            }
        ],
        "connections": [
            {"ref_id": "support", "geometry_type": "Vertex", "orientation": orientation, "appliedCondition": None}
        ],
        "db": {
            "materials": {
                "steel": {
                    "related_elements": ["beam"],
                    "properties": {"YoungModulus": ELASTIC["E"], "PoissonRatio": ELASTIC["NU"], "MassDensity": 7850.0},
                }
            },
            "profiles": {
                "rectangle": {
                    "related_elements": ["beam"],
                    "type": "IfcRectangleProfileDef",
                    "ProfileType": "AREA",
                    "XDim": 0.2,
                    "YDim": 0.3,
                }
            },
        },
    }
    path = tmp_path / "model.comm"
    CommandFileConstructor(data).create_comm(path, cases=[])
    return {
        statement.targets[0].id: statement.value
        for statement in ast.parse(path.read_text()).body
        if isinstance(statement, ast.Assign)
        and isinstance(statement.value, ast.Call)
        and isinstance(statement.value.func, ast.Name)
    }


def keyword(call, name):
    return next(arg.value for arg in call.keywords if arg.arg == name)


def material_properties(commands):
    return {
        name: {arg.arg: ast.literal_eval(arg.value) for arg in keyword(call, "ELAS").keywords}
        for name, call in commands.items()
        if call.func.id == "DEFI_MATERIAU"
    }


def assigned_materials(commands, materials):
    return {
        group: materials[keyword(assignment, "MATER").id]
        for assignment in keyword(commands["material"], "AFFE").elts
        for group in ast.literal_eval(keyword(assignment, "GROUP_MA"))
    }


def test_rigid_arm_has_zero_density_and_keeps_its_stiffness(tmp_path):
    commands = render_commands(tmp_path, eccentricity={"vector": [0.0, 0.0, 0.2]})
    group = "beam_1DR_support"
    materials = assigned_materials(commands, material_properties(commands))
    assert materials["beam"] == MEMBER_MATERIAL
    assert materials[group]["RHO"] == 0.0
    assert {key: materials[group][key] for key in ELASTIC} == ELASTIC

    sections = {
        group: {arg.arg: ast.literal_eval(arg.value) for arg in section.keywords if arg.arg != "GROUP_MA"}
        for section in keyword(commands["element"], "POUTRE").elts
        for group in ast.literal_eval(keyword(section, "GROUP_MA"))
    }
    assert sections[group] == {"SECTION": "RECTANGLE", "CARA": ("HY", "HZ"), "VALE": (1.0, 1.0)}


def test_rigid_arm_material_name_fits_legacy_code_aster(tmp_path):
    commands = render_commands(tmp_path, eccentricity={"vector": [0.0, 0.0, 0.2]})
    group = "beam_1DR_support"
    assignments = keyword(commands["material"], "AFFE")
    assert isinstance(assignments, ast.Tuple)
    (concept,) = (
        keyword(assignment, "MATER")
        for assignment in assignments.elts
        if isinstance(assignment, ast.Call) and group in ast.literal_eval(keyword(assignment, "GROUP_MA"))
    )
    assert isinstance(concept, ast.Name)
    assert len(concept.id) <= 8, f"Code_Aster concept name exceeds eight characters: {concept.id}"


def test_model_without_eccentricity_defines_only_member_material(tmp_path):
    commands = render_commands(tmp_path, eccentricity=None)
    materials = material_properties(commands)
    assert list(materials.values()) == [MEMBER_MATERIAL]
    assert assigned_materials(commands, materials) == {"beam": MEMBER_MATERIAL}
