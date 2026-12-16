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

"""A surface support holds the nodes of its members inside it, along the directions that both its condition and the
relationship hold rigidly. The command file plans those rows on the mesh it reads (runtime.plan_surface_ties),
leaving a row out at a node that other rows hold already. Its springs are not written yet, with a warning naming
it. The analyses of such supports are in test_codeaster.py."""

import ast
import logging

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import coupling_split_points, held_on_face
from ifc2ca.runtime import group_nodes, group_of_nodes, plan_surface_ties
from ifc2ca.scriptCodeAster import CommandFileConstructor

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


@pytest.mark.parametrize(
    "support, relation, held",
    [
        ([X, Y, Z], [X, Y, Z], [X, Y, Z]),
        ([Z], [X, Y, Z], [Z]),
        ([X, Y, Z], [X, Y], [X, Y]),
        ([Z], [X, Y], []),
        ([], [X, Y, Z], []),
    ],
)
def test_a_member_is_held_where_both_the_support_and_the_relationship_hold(support, relation, held):
    found = held_on_face(support, relation)
    assert len(found) == len(held)
    # The same directions, whatever the basis: each found one lies in the span of the expected ones and back.
    if held:
        assert np.linalg.matrix_rank(np.vstack([found, held])) == len(held)


def _data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _comm(ifc_file, tmp_path):
    CommandFileConstructor(_data(ifc_file)).create_comm(tmp_path / "model.comm", cases=["LC"])
    return (tmp_path / "model.comm").read_text()


def _plan_call(comm):
    """The call of plan_surface_ties in the command file, parsed."""
    start = comm.index("surface_ties, surface_groups = plan_surface_ties(")
    end = comm.index("\n)", start) + 2
    return ast.parse(comm[start:end]).body[0].value


@pytest.mark.parametrize(
    "support, relation, dofs",
    [
        ("pinned", "none", ["DX", "DY", "DZ"]),
        ("dof:f,f,t,f,f,f", "none", ["DZ"]),
        ("pinned", "dof:t,t,f,f,f,f", ["DX", "DY"]),
    ],
)
def test_the_rows_hold_the_members_nodes_inside_the_support(shells, tmp_path, support, relation, dofs):
    comm = _comm(shells.rooted_beam(support=support, relation=relation), tmp_path)
    (planned,) = ast.literal_eval(_plan_call(comm).args[3])
    assert planned["group"].endswith("_2DC_" + planned["group"].split("_2DC_")[1])
    assert sorted(dof for row in planned["rows"] for dof in row["DDL_1"]) == dofs


def test_the_springs_of_a_surface_support_are_named_in_a_warning(shells, tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        comm = _comm(shells.rooted_beam(support="spring:1e7:0"), tmp_path)
    (warning,) = [r.getMessage() for r in caplog.records if "springs of surface connections" in r.getMessage()]
    assert "'Ground'" in warning
    # Its springs alone hold the beam: no row is written.
    assert "plan_surface_ties(" not in comm


class FakeMesh:
    """The few calls the command file makes on Code_Aster's mesh, over given nodes and node groups."""

    def __init__(self, points, groups):
        self.points, self.groups = np.asarray(points, dtype=float), dict(groups)

    def getNumberOfNodes(self):
        return len(self.points)

    def getCoordinates(self):
        values = self.points.ravel().tolist()
        return type("Coordinates", (), {"getValues": lambda self: values})()

    def getNodes(self, name):
        return list(self.groups[name])

    def hasGroupOfNodes(self, name):
        return name in self.groups

    def make(self, occurrences):
        """Make the node groups as DEFI_GROUP does, from the occurrences in order."""
        for group in occurrences:
            if "NUME_INIT" in group:
                nodes = self.groups[group["GROUP_NO"]][group["NUME_INIT"] - 1 : group["NUME_FIN"]]
            else:
                nodes = [node for name in group["UNION"] for node in self.groups[name]]
            self.groups[group["NOM"]] = nodes


def test_the_nodes_a_row_is_left_out_at_get_a_group_picked_from_the_support():
    """DEFI_GROUP takes no list of nodes: the nodes are picked by their positions in the support's group, as the
    mesh lists it, a run of positions at a time. A node of another group at the same place stays out."""
    points = SLAB_POINTS + [(2.0, 0.0, 0.0)]
    mesh = FakeMesh(points, {"F1": [3, 2, 4, 0, 1], "PT_1": [5]})
    made = group_of_nodes(mesh.getNodes, "FS_1", [2, 4, 1], "F1")
    assert made == [
        {"NOM": "FS_1_1", "GROUP_NO": "F1", "NUME_INIT": 2, "NUME_FIN": 3},
        {"NOM": "FS_1_2", "GROUP_NO": "F1", "NUME_INIT": 5, "NUME_FIN": 5},
        {"NOM": "FS_1", "UNION": ("FS_1_1", "FS_1_2")},
    ]
    made += group_of_nodes(mesh.getNodes, "FS_2", [2], "F1")
    assert made[-1] == {"NOM": "FS_2", "GROUP_NO": "F1", "NUME_INIT": 2, "NUME_FIN": 2}
    mesh.make(made)
    assert sorted(mesh.groups["FS_1"]) == [1, 2, 4] and mesh.groups["FS_2"] == [2]


def test_the_command_file_plans_the_surface_rows_with_its_own_copy_of_the_planner(shells, tmp_path):
    """The command file carries the planner's source: run on a mesh where nothing else meets the supports'
    nodes, its block writes every row of each support, whole."""
    comm = _comm(shells.grounded_slab(held=True), tmp_path)
    call = _plan_call(comm)
    supports = ast.literal_eval(call.args[3])
    holders = ast.literal_eval(call.args[2])
    groups = {support["group"]: [i] for i, support in enumerate(supports)}
    groups.update({holder["group"]: [] for holder in holders})
    points = [(10.0 * i, 0.0, 0.0) for i in range(len(supports))]
    start = comm.index("\n", comm.index("mesh = LIRE_MAILLAGE("))
    block = comm[start : comm.index("\n)", comm.index("surface_ties, surface_groups = ")) + 2]
    space = {"mesh": FakeMesh(points, groups)}
    exec(block, space)
    assert len(space["surface_ties"]) == sum(len(support["rows"]) for support in supports)
    assert not any("SANS_GROUP_NO" in tie for tie in space["surface_ties"])


# The plan on small meshes: a slab's nodes in a row along x, one every metre, 0 to 4, and the nodes of other groups
# at the same places, numbered from 10.
SLAB = ("member", "slab")
TOL = 1e-6


def _row(axis, dof):
    return {"axis": axis, "DDL_1": (dof,), "COEF_MULT_1": (1.0,), "DDL_2": (dof,), "COEF_MULT_2": (0.0,)}


def _support(group, member=SLAB):
    return {"node": member, "group": group, "rows": [_row(X, "DX"), _row(Y, "DY"), _row(Z, "DZ")]}


def _plan(points, groups, holders, supports):
    """The rows planned on a mesh of the given nodes and groups, and its groups once the plan's are made."""
    mesh = FakeMesh(points, groups)
    ties, made = plan_surface_ties(np.asarray(points, dtype=float), group_nodes(mesh, {}), holders, supports, TOL)
    mesh.make(made)
    return ties, mesh.groups


def _left_out(ties, made):
    """The nodes each written row is left out at, by its group and degree of freedom."""
    return {
        (tie["GROUP_NO_1"][0], tie["DDL_1"][0]): sorted(n for name in tie.get("SANS_GROUP_NO", ()) for n in made[name])
        for tie in ties
    }


SLAB_POINTS = [(float(x), 0.0, 0.0) for x in range(5)]


def test_two_supports_side_by_side_hold_their_common_nodes_once():
    groups = {"F1": [0, 1, 2], "F2": [2, 3, 4]}
    ties, made = _plan(SLAB_POINTS, groups, [], [_support("F1"), _support("F2")])
    assert _left_out(ties, made) == {
        **{("F1", dof): [] for dof in ("DX", "DY", "DZ")},
        **{("F2", dof): [2] for dof in ("DX", "DY", "DZ")},
    }


def test_the_plan_takes_points_of_a_plane_mesh_as_x_and_y():
    groups = {"F1": [0, 1, 2], "F2": [2, 3, 4]}
    plane = [point[:2] for point in SLAB_POINTS]
    assert _left_out(*_plan(plane, groups, [], [_support("F1"), _support("F2")])) == _left_out(
        *_plan(SLAB_POINTS, groups, [], [_support("F1"), _support("F2")])
    )


def test_a_support_held_all_over_by_an_earlier_one_writes_no_row():
    groups = {"F1": [0, 1, 2, 3, 4], "F2": [1, 2]}
    ties, made = _plan(SLAB_POINTS, groups, [], [_support("F1"), _support("F2")])
    assert {tie["GROUP_NO_1"][0] for tie in ties} == {"F1"}


def _post(holds, sans=()):
    """A point connection at x = 2 (node 10) holding the directions given, the slab (node 2) rigidly tied to it."""
    conn = ("conn", "post")
    return [
        {
            "node": conn,
            "group": "PC",
            "links": [{"to": None, "axes": list(holds), "sans": [list(sans) for _ in holds]}],
        },
        {"node": SLAB, "group": "SLAB_0DC_PC", "links": [{"to": conn, "axes": [X, Y, Z], "sans": [[], [], []]}]},
    ]


def test_a_post_under_a_support_leaves_out_the_rows_it_holds_at_its_node():
    points = SLAB_POINTS + [(2.0, 0.0, 0.0)] * 6
    groups = {"F1": [0, 1, 2, 3, 4], "PC": [10], "SLAB_0DC_PC": [2]}
    ties, made = _plan(points, groups, _post([Z]), [_support("F1")])
    assert _left_out(ties, made) == {("F1", "DX"): [], ("F1", "DY"): [], ("F1", "DZ"): [2]}


def test_a_post_whose_row_is_left_out_there_leaves_the_support_whole():
    points = SLAB_POINTS + [(2.0, 0.0, 0.0)] * 6
    groups = {"F1": [0, 1, 2, 3, 4], "PC": [10], "SLAB_0DC_PC": [2], "PT_1": [2, 10]}
    ties, made = _plan(points, groups, _post([Z], sans=["PT_1"]), [_support("F1")])
    assert _left_out(ties, made) == {("F1", dof): [] for dof in ("DX", "DY", "DZ")}


def test_a_column_tied_to_the_slab_inside_a_support_leaves_the_support_whole():
    """The joint holds nothing to the ground: the column's own support is at its foot, elsewhere."""
    column, joint = ("member", "column"), ("conn", "joint")
    points = SLAB_POINTS + [(2.0, 0.0, 0.0)] * 6 + [(2.0, 0.0, 0.0)]
    groups = {"F1": [0, 1, 2, 3, 4], "JOINT": [10], "SLAB_0DC_JOINT": [2], "COLUMN_0DC_JOINT": [11]}
    holders = [
        {"node": joint, "group": "JOINT", "links": [{"to": None, "axes": [], "sans": []}]},
        {"node": SLAB, "group": "SLAB_0DC_JOINT", "links": [{"to": joint, "axes": [X, Y, Z], "sans": [[], [], []]}]},
        {
            "node": column,
            "group": "COLUMN_0DC_JOINT",
            "links": [{"to": joint, "axes": [X, Y, Z], "sans": [[], [], []]}],
        },
    ]
    ties, made = _plan(points, groups, holders, [_support("F1")])
    assert _left_out(ties, made) == {("F1", dof): [] for dof in ("DX", "DY", "DZ")}


def test_a_beam_on_its_own_support_tied_along_a_slab_on_another_is_held_once():
    """A slab on one surface support and an edge beam on its own, tied along a line connection at x = 1 to 3: the
    beam's rows are left out where the slab, held already, holds it through the line."""
    beam, line = ("member", "beam"), ("conn", "line")
    points = SLAB_POINTS + [(float(x), 0.0, 0.0) for x in range(1, 4)] * 2
    # The line's nodes are 5 to 7, the beam's 8 to 10, at x = 1, 2, 3.
    groups = {"F1": [0, 1, 2, 3, 4], "F2": [8, 9, 10], "LINE": [5, 6, 7], "SLAB_1DC_LINE": [1, 2, 3]}
    groups["BEAM_1DC_LINE"] = [8, 9, 10]
    rigid = {"axes": [X, Y, Z], "sans": [[], [], []]}
    holders = [
        {"node": line, "group": "LINE", "links": [{"to": None, "axes": [], "sans": []}]},
        {"node": SLAB, "group": "SLAB_1DC_LINE", "links": [{"to": line, **rigid}]},
        {"node": beam, "group": "BEAM_1DC_LINE", "links": [{"to": line, **rigid}]},
    ]
    ties, made = _plan(points, groups, holders, [_support("F1"), _support("F2", member=beam)])
    assert {key: nodes for key, nodes in _left_out(ties, made).items() if key[0] == "F1"} == {
        ("F1", dof): [] for dof in ("DX", "DY", "DZ")
    }
    # Left out at all its nodes, the beam's support writes no row: the slab holds the beam all along.
    assert not any(tie["GROUP_NO_1"] == ("F2",) for tie in ties)


def test_a_line_crossing_a_supports_border_on_the_slab_is_split_there(shells):
    """The slab's partition puts a vertex where the line crosses the border of a surface support of the slab, so
    the line and the members along it are split there too, and their nodes pair up."""
    data = _data(shells.grounded_slab(held=True))
    line = next(conn for conn in data["connections"] if conn["Name"] == "Line")
    assert [1.0, shells.GROUND_Y / 2, 0.0] in [
        [round(v, 9) for v in p] for p in coupling_split_points(data)[line["ref_id"]]
    ]
