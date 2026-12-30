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

"""The internal forces of the members, read from a MED file written by hand as Code_Aster writes it. The tests on real
runs, against closed forms, are in test_codeaster.py."""

import shutil

import h5py
import meshlane
import numpy as np
import pytest

from ifc2ca import Ifc2CA, ca2ifc, internal_forces, results
from ifc2ca.__main__ import main
from ifc2ca.errors import Ifc2CAError
from ifc2ca.scriptCodeAster import CommandFileConstructor

# A beam along x over the nodes 0 to 3. The mesh lists its elements out of order, two of them from their far node, and
# among them a spring without length, [2, 4], which is no member's. Point connections join the beam at its start and,
# with an eccentricity, at node 1; a line crosses it at node 2. And a slab of two triangles and two quadrangles: with
# one element of a type, an order of its values node by node would read the same as the file's, element by element.
BEAM_POINTS = [[0, 0, 0], [1, 0, 0], [3, 0, 0], [4, 0, 0], [3, 0, 0]]
SLAB_POINTS = [[0, 5, 0], [1, 5, 0], [1, 6, 0], [0, 6, 0], [2, 5, 0], [2, 6, 0], [3, 5, 0], [3, 6, 0]]
CELLS = {
    "line": [[3, 2], [2, 4], [0, 1], [2, 1]],
    "quad": [[5, 6, 7, 8], [6, 9, 10, 7]],
    "triangle": [[9, 11, 10], [11, 12, 10]],
}
POINT_SETS = {"CM_1_0DC_PC_7": np.array([0]), "CM_1_0DC_PC_8": np.array([1]), "CM_1_1DC_CC_9": np.array([2])}
BEAM = {
    "ref_id": "IfcStructuralCurveMember|1",
    "Name": "Beam",
    "GlobalId": "B",
    "geometry_type": "Edge",
    "origin": [0.0, 0.0, 0.0],
    "connections": [
        {"related_connection": "IfcStructuralPointConnection|7"},
        {
            "related_connection": "IfcStructuralPointConnection|8",
            "eccentricity": {"point_on_member": (1.0, 0.0, 0.0)},
        },
        {"related_connection": "IfcStructuralCurveConnection|9"},
    ],
}
SLAB = {
    "ref_id": "IfcStructuralSurfaceMember|2",
    "Name": "Slab",
    "GlobalId": "S",
    "geometry_type": "Face",
    "origin": [0.0, 5.0, 0.0],
    "orientation": np.eye(3).tolist(),
    "connections": [{"related_connection": "IfcStructuralCurveConnection|9"}],
}
# The slab's nodes on that line where a test draws it across the slab, between its second quadrangle and its triangles.
SLAB_LINE = {"SM_2_1DC_CC_9": np.array([10, 9])}
DATA = {"load_cases": [{"Name": "LC1"}, {"Name": "LC2"}], "members": [BEAM, SLAB], "connections": []}
CASES = pytest.mark.parametrize("instant, case", [(1, "LC1"), (2, "LC2")])


def _value(instant, cell, corner, component):
    """A value that tells its place: instant 2, cell 3 of its type, node 1 of it and component 4 give 2314."""
    return float(1000 * instant + 100 * cell + 10 * corner + component)


def _write_field(med, name, components, types, profile=None):
    """A field at the nodes of the elements as MED keeps it: for each component, the elements one after the other, each
    with its nodes in turn. types: the types it is written on, as MED and as meshlane name them. profile: the elements
    it is written on, by their places in the type from 1; None for all."""
    field = med.create_group(f"CHA/{name}")
    field.attrs["NOM"] = np.bytes_("".join(f"{component:<16}" for component in components))
    for instant in (1, 2):
        for med_type, cell_type in types.items():
            cells = CELLS[cell_type]
            support = f"{instant:020d}{instant:020d}/NOE.{med_type}"
            values = field.create_group(f"{support}/{'PROFILE' if profile else 'MED_NO_PROFILE_INTERNAL'}")
            values.attrs["NBR"], values.attrs["NGA"] = len(cells), len(cells[0])
            values["CO"] = [
                _value(instant, cell, corner, k)
                for k in range(len(components))
                for cell in ([place - 1 for place in profile] if profile else range(len(cells)))
                for corner in range(len(cells[0]))
            ]


@pytest.fixture
def run(tmp_path):
    """The mesh meshlane reads from a result file, and the forces of its elements."""
    path = tmp_path / "run.rmed"
    with h5py.File(path, "w") as med:
        # The spring's element, the second, has no forces in the file.
        med["PROFILS/PROFILE/PFL"] = [1, 3, 4]
        _write_field(med, "CURVE_ELEMENT_FORCE", internal_forces.CURVE_FORCES, {"SE2": "line"}, profile=[1, 3, 4])
        slab_types = {"TR3": "triangle", "QU4": "quad"}
        _write_field(med, "SURFACE_ELEMENT_FORCE", internal_forces.SURFACE_FORCES, slab_types)
    result = meshlane.Mesh(
        np.array(BEAM_POINTS + SLAB_POINTS, dtype=float),
        [(cell_type, np.array(cells)) for cell_type, cells in CELLS.items()],
        cell_data={"cell_tags": [np.array([-1, 0, -1, -1]), np.array([-2, -2]), np.array([-2, -2])]},
        point_sets=POINT_SETS,
    )
    result.cell_tags = {-1: ["CM_1"], -2: ["SM_2"]}
    return result, internal_forces.read_element_forces(path)


def _rows(run, item, case):
    result, forces = run
    rows = results.member_rows(result, DATA, "LC", "InternalForces", forces)
    return [row for row in rows if row["item"] == item and row["case"] == case]


def test_the_values_are_read_in_the_order_of_the_file(run):
    _, forces = run
    for i, by_type in enumerate(forces, start=1):
        for cell_type, cells in CELLS.items():
            for cell, corner, k in np.ndindex(len(cells), len(cells[0]), 6):
                read = by_type[cell_type][k, cell, corner]
                spring = cell_type == "line" and cell == 1
                assert np.isnan(read) if spring else read == _value(i, cell, corner, k)


def _assert_means(rows, places, instant):
    """Each row holds the mean of the values at its places, (cell, node of the cell) of the member's elements."""
    components = internal_forces.CURVE_FORCES if "s" in rows[0] else internal_forces.SURFACE_FORCES
    for row, meeting in zip(rows, places, strict=True):
        for k, name in enumerate(components):
            expected = np.mean([_value(instant, cell, corner, k) for cell, corner in meeting])
            assert row[name] == pytest.approx(expected)


@CASES
def test_a_node_where_a_point_connection_or_a_line_joins_a_beam_has_the_forces_before_and_after_it(run, instant, case):
    rows = _rows(run, "Beam", case)
    # Not at the beam's start, where one element is.
    places = [(0, 0.0), (1, 1.0), (1, 1.0), (2, 3.0), (2, 3.0), (3, 4.0)]
    assert [(row["node"], row["s"]) for row in rows] == places
    _assert_means(rows, [[(2, 0)], [(2, 1)], [(3, 1)], [(3, 0)], [(0, 1)], [(0, 0)]], instant)


@CASES
@pytest.mark.parametrize("kind", ["1DC", "2DC"])
def test_a_beam_along_a_connection_has_one_mean_inside_it_and_two_rows_where_it_ends(run, instant, case, kind):
    # The line, or a surface, holds the beam from its start to node 2, and the mesh lists its nodes out of order.
    run[0].point_sets = {f"CM_1_{kind}_CC_9": np.array([2, 0, 1])}
    rows = _rows(run, "Beam", case)
    assert [row["node"] for row in rows] == [0, 1, 2, 2, 3]
    _assert_means(rows, [[(2, 0)], [(2, 1), (3, 1)], [(3, 0)], [(0, 1)], [(0, 0)]], instant)


def _written_loads(run, ifc_file, item, kind):
    """The load configuration written into the file for each case, of a member standing in for its one of the kind. The
    caller keeps the file: its entities cannot be read once it is gone."""
    (member,) = ifc_file.by_type(f"IfcStructural{kind}Member")
    group = {"GlobalId": "0" * 22, "RelatedObjects": []}
    groups = [{"assignment": ifc_file.create_entity("IfcRelAssignsToGroup", **group)} for _ in DATA["load_cases"]]
    ca2ifc.internal_forces_to_ifc(ifc_file, *run, DATA["load_cases"], groups, [{**item, "id": member.id()}])
    loads = [reaction.AppliedLoad for reaction in ifc_file.by_type(f"IfcStructural{kind}Reaction")]
    assert len(loads) == len(DATA["load_cases"])
    return loads


def test_the_ifc_file_has_one_value_at_a_joint_the_mean_of_both_sides(run, shells):
    ifc_file = shells.jointed_beam()
    for instant, load in enumerate(_written_loads(run, ifc_file, BEAM, "Curve"), start=1):
        assert load.Locations == ((0.0,), (1.0,), (3.0,), (4.0,)) and len(load.Values) == 4
        assert load.Values[1].ForceX == np.mean([_value(instant, 2, 1, 0), _value(instant, 3, 1, 0)])


def test_the_ifc_file_has_one_value_at_a_node_on_a_line_of_a_slab_the_mean_of_its_elements(run, shells):
    run[0].point_sets = SLAB_LINE
    ifc_file = shells.plate()
    for instant, load in enumerate(_written_loads(run, ifc_file, SLAB, "Surface"), start=1):
        assert len(set(load.Locations)) == len(load.Values) == len(SLAB_POINTS)
        # Node 9, the fifth of the slab: the first triangle and the second quadrangle.
        assert load.Values[4].LinearForceX == np.mean([_value(instant, 0, 0, 0), _value(instant, 1, 1, 0)])


@CASES
def test_a_node_of_a_slab_has_the_mean_of_the_slabs_elements_there(run, instant, case):
    rows = _rows(run, "Slab", case)
    assert [row["node"] for row in rows] == list(range(5, 13))
    for row in rows:
        meeting = [
            (cell, nodes.index(row["node"]))
            for cell_type in ("triangle", "quad")
            for cell, nodes in enumerate(CELLS[cell_type])
            if row["node"] in nodes
        ]
        for k, name in enumerate(internal_forces.SURFACE_FORCES):
            assert row[name] == pytest.approx(np.mean([_value(instant, cell, corner, k) for cell, corner in meeting]))


def test_the_elements_of_a_slab_stand_once_with_their_nodes_in_order(run):
    data = results.nested_rows(results.surface_element_rows(run[0], DATA))
    nodes = CELLS["triangle"] + CELLS["quad"]
    # With no line across the slab each node has one row, and the slab's nodes are those from 5.
    rows = [[node - 5 for node in element] for element in nodes]
    assert data == {"SurfaceElements": {"S": {"item": "Slab", "nodes": nodes, "rows": rows}}}
    # The rows are counted from 0 in each member.
    two = {**DATA, "members": [SLAB, {**SLAB, "Name": "Other", "GlobalId": "O"}]}
    assert [element["rows"] for element in results.surface_element_rows(run[0], two)] == rows * 2


@CASES
def test_a_node_on_a_line_across_a_slab_has_a_row_for_each_side(run, instant, case):
    run[0].point_sets = SLAB_LINE
    rows = _rows(run, "Slab", case)
    # At nodes 9 and 10 the triangles' side comes first, as member_cells lists them first.
    assert [row["node"] for row in rows] == [5, 6, 7, 8, 9, 9, 10, 10, 11, 12]
    node_9, node_10 = [[(0, 0)], [(1, 1)]], [[(0, 2), (1, 2)], [(1, 2)]]
    places = [[(0, 0)], [(0, 1), (1, 0)], [(0, 2), (1, 3)], [(0, 3)], *node_9, *node_10, [(0, 1), (1, 0)], [(1, 1)]]
    _assert_means(rows, places, instant)
    elements = results.surface_element_rows(run[0], DATA)
    assert [element["rows"] for element in elements] == [[4, 8, 6], [8, 9, 6], [0, 1, 2, 3], [1, 5, 7, 2]]


# A square of four by four quadrangles, numbered row by row as its nodes are: the node i, j is 5 j + i. Round the node
# in the middle, 12, are the elements 5 and 6 below it and 9 and 10 above it.
ACROSS, UPWARDS = [10, 11, 12, 13, 14], [2, 7, 12, 17, 22]
LINES = {
    "across, to the edge": ([ACROSS], {12: [[5, 6], [9, 10]], 10: [[4], [8]], 7: [[1, 2, 5, 6]]}),
    "ending inside": ([ACROSS[:3]], {11: [[4, 5], [8, 9]], 12: [[5, 6, 9, 10]]}),
    "crossing": ([ACROSS, UPWARDS], {12: [[5], [6], [9], [10]]}),
    "a corner": ([ACROSS[2:], UPWARDS[2:]], {12: [[5, 6, 9], [10]]}),
    "a T": ([ACROSS, UPWARDS[2:]], {12: [[5, 6], [9], [10]]}),
    "end to end": ([ACROSS[:3], ACROSS[2:]], {12: [[5, 6], [9, 10]]}),
    "along the edge": ([[0, 1, 2, 3, 4]], {0: [[0]], 2: [[1, 2]]}),
    # The edge from 7 to 12 joins the two lines and is on neither.
    "an element apart": ([ACROSS, [5, 6, 7, 8, 9]], {12: [[5, 6], [9, 10]], 7: [[1, 2], [5, 6]]}),
}


def _square(kind, groups):
    """The square's mesh, with the nodes of each of its connections of the kind, and the square."""
    points = [[i, j, 0] for j in range(5) for i in range(5)]
    cells = [[5 * j + i, 5 * j + i + 1, 5 * j + i + 6, 5 * j + i + 5] for j in range(4) for i in range(4)]
    point_sets = {f"SM_3_{kind}_{i}": np.array(nodes[::-1]) for i, nodes in enumerate(groups)}
    tags = {"cell_tags": [np.full(len(cells), -3)]}
    result = meshlane.Mesh(np.array(points, float), [("quad", np.array(cells))], cell_data=tags, point_sets=point_sets)
    result.cell_tags = {-3: ["SM_3"]}
    connections = [{"related_connection": str(i)} for i in range(len(groups))]
    return result, {**SLAB, "origin": [0.0, 0.0, 0.0], "connections": connections}


def _elements_by_side(result, square):
    """By node of the square, the elements on each of its sides, in turn."""
    by_node = {}
    for node, side in internal_forces.member_sides(result, "SM_3", square):
        by_node.setdefault(node, []).append([cell for _, cell, _ in side])
    return by_node


@pytest.mark.parametrize("lines, expected", LINES.values(), ids=LINES)
def test_the_lines_on_a_surface_part_the_elements_round_their_nodes(lines, expected):
    by_node = _elements_by_side(*_square("1DC", lines))
    assert {node: by_node[node] for node in expected} == expected
    # Each of the 16 elements is on one side of each of its 4 nodes.
    assert sorted(by_node) == list(range(25)) and sum(len(cells) for s in by_node.values() for cells in s) == 64


def test_a_surface_connection_parts_no_surface():
    assert all(len(sides) == 1 for sides in _elements_by_side(*_square("2DC", [[6, 7, 8, 11, 12, 13]])).values())


@pytest.fixture
def meshed(portal_frame_path, tmp_path):
    """The frame's project and its mesh, made without Salome, with a stand-in .med beside it."""
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    project = Ifc2CA(path)
    mesh = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    (project.folder_path / f"{mesh['name']}.med").touch()
    return project, mesh, path


def test_the_elements_are_read_once_for_the_cases_and_the_combinations(meshed, monkeypatch):
    project, mesh, _ = meshed
    calls = []
    monkeypatch.setattr(
        "ifc2ca.ifc2ca.field_rows", lambda path, data, scope, fields, _: calls.append((scope, fields)) or []
    )
    for scope in ("LC", "COMB"):
        (project.folder_path / f"{mesh['name']}_{scope}.rmed").touch()
    project.read_results(mesh, "Any", ["SurfaceElements", "InternalForces"])
    assert calls == [("LC", ["SurfaceElements", "InternalForces"]), ("COMB", ["InternalForces"])]


@pytest.mark.parametrize("form", ["csv", "json", "ifc"])
def test_a_run_without_the_forces_of_the_elements_is_refused_by_name(meshed, monkeypatch, form):
    project, mesh, path = meshed
    before = path.read_bytes()
    with h5py.File(project.folder_path / f"{mesh['name']}_LC.rmed", "w") as med:
        med.create_group("CHA/ELEMENT_FORCE")
    monkeypatch.setattr(meshlane, "read", lambda *args: None)
    with pytest.raises(SystemExit, match="_LC.rmed has no field CURVE_ELEMENT_FORCE or SURFACE_ELEMENT_FORCE"):
        main([str(path), "results", "--mesh", mesh["name"], "--target", "LoadCase", "--format", form])
    assert path.read_bytes() == before


def test_a_refused_run_leaves_no_result_groups_in_the_open_file(meshed, monkeypatch):
    project, mesh, _ = meshed
    with h5py.File(project.folder_path / f"{mesh['name']}_LC.rmed", "w") as med:
        med.create_group("CHA/ELEMENT_FORCE")
    monkeypatch.setattr(meshlane, "read", lambda *args: None)
    with pytest.raises(Ifc2CAError, match="Run Code_Aster again"):
        project.write_results_to_ifc(mesh, "LoadCase", ["InternalForces"])
    assert not project.file.by_type("IfcStructuralResultGroup")


def test_the_elements_are_not_written_into_the_ifc_file(meshed, portal_frame_path):
    _, mesh, path = meshed
    with pytest.raises(SystemExit, match="SurfaceElements are written with --format csv or json"):
        main([str(path), "results", "--mesh", mesh["name"], "--format", "ifc", "--fields", "SurfaceElements"])
    assert path.read_bytes() == portal_frame_path.read_bytes()


def test_the_command_file_writes_the_forces_of_the_members_elements_alone(shells, tmp_path):
    # A frame of beams alone has no surface field, and a plate no curve field.
    for ifc_file, present, absent in (
        (shells.hinged_frame(beam_offset=0.3), "CURVE_ELEMENT_FORCE", "SURFACE_ELEMENT_FORCE"),
        (shells.plate(), "SURFACE_ELEMENT_FORCE", "CURVE_ELEMENT_FORCE"),
    ):
        project = Ifc2CA(ifc_file=ifc_file)
        data = project.parse_model(project.get_models()[0])
        CommandFileConstructor(data).create_comm(tmp_path / "model.comm", cases=["LC"])
        block = (tmp_path / "model.comm").read_text().split("# STEP: RESULT EXTRACTION")[1]
        members = tuple(results.getGroupName(member["ref_id"]) for member in data["members"])
        assert f'GROUP_MA={members},\n            NOM_CHAM="EFGE_ELNO",\n            NOM_CHAM_MED="{present}"' in block
        assert absent not in block
