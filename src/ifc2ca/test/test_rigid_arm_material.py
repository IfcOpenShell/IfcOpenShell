# This file was generated with the assistance of an AI coding tool.

import ast

from ifc2ca import Ifc2CA
from ifc2ca.scriptCodeAster import CommandFileConstructor

ELASTIC = {"E": 210e9, "NU": 0.3}
MEMBER_MATERIAL = {**ELASTIC, "RHO": 7850.0}


def render_commands(shells, tmp_path, *, eccentric):
    # The hinged frame's beam is joined to the knee with an eccentricity when it is offset from it.
    path = tmp_path / "frame.ifc"
    shells.hinged_frame(beam_offset=0.15 if eccentric else 0.0).write(str(path))
    project = Ifc2CA(path)
    data = project.parse_model(project.get_models()[0])
    materials = data["db"]["materials"]
    for material in materials.values():
        material["properties"].update(YoungModulus=ELASTIC["E"], PoissonRatio=ELASTIC["NU"], MassDensity=7850.0)
    comm_path = tmp_path / "model.comm"
    CommandFileConstructor(data).create_comm(comm_path, cases=[], check_connections=False)
    return {
        statement.targets[0].id: statement.value
        for statement in ast.parse(comm_path.read_text()).body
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


def arm_group(commands):
    (group,) = {
        group
        for assignment in keyword(commands["material"], "AFFE").elts
        for group in ast.literal_eval(keyword(assignment, "GROUP_MA"))
        if "_1DR_" in group
    }
    return group


def test_rigid_arm_is_massless_with_unit_stiffness(shells, tmp_path):
    commands = render_commands(shells, tmp_path, eccentric=True)
    group = arm_group(commands)
    materials = assigned_materials(commands, material_properties(commands))
    assert materials.pop(group) == {"E": 1.0, "NU": 0.0, "RHO": 0.0}
    assert list(materials.values()) == [MEMBER_MATERIAL] * 2


def test_rigid_arm_material_name_fits_legacy_code_aster(shells, tmp_path):
    commands = render_commands(shells, tmp_path, eccentric=True)
    group = arm_group(commands)
    (concept,) = (
        keyword(assignment, "MATER")
        for assignment in keyword(commands["material"], "AFFE").elts
        if group in ast.literal_eval(keyword(assignment, "GROUP_MA"))
    )
    assert isinstance(concept, ast.Name)
    assert len(concept.id) <= 8, f"Code_Aster concept name exceeds eight characters: {concept.id}"


def test_model_without_eccentricity_defines_only_member_material(shells, tmp_path):
    commands = render_commands(shells, tmp_path, eccentric=False)
    materials = material_properties(commands)
    assert list(materials.values()) == [MEMBER_MATERIAL]
    assert list(assigned_materials(commands, materials).values()) == [MEMBER_MATERIAL] * 2
