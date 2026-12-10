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

"""A stiffness by length on a curve connection becomes, at each node, that stiffness times the node's length."""

import meshlane
import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import plan_springs
from ifc2ca.scriptCodeAster import CommandFileConstructor

# A connection along x from 0 to 6 in three segments of 1, 2 and 3, so that its four nodes stand for
# 0.5, 1.5, 2.5 and 1.5.
XS = (0.0, 1.0, 3.0, 6.0)
LENGTHS = (0.5, 1.5, 2.5, 1.5)
K = (1.0e6, 2.0e6, 3.0e6, 0.0, 0.0, 4.0e5)


def _mesh(member_nodes=False):
    points = [(x, 0.0, 0.0) for x in XS]
    lines = [[0, 1], [1, 2], [2, 3]]
    if member_nodes:
        # The member's nodes, at the same places, each joined to its connection node by a zero-length segment.
        points += [(x, 0.0, 0.0) for x in XS]
        lines += [[i, i + 4] for i in range(4)]
    cells = [("vertex", np.array([[0], [1], [2], [3]])), ("line", np.array(lines))]
    cell_sets = {
        "CC_1_0D": [np.arange(4), np.array([], dtype=int)],
        "CC_1": [np.array([], dtype=int), np.arange(3)],
    }
    if member_nodes:
        cell_sets["SM_2_1DS_CC_1"] = [np.array([], dtype=int), np.arange(3, 7)]
    return meshlane.Mesh(np.array(points), cells, cell_sets=cell_sets)


def _connection(stiffnesses, related=()):
    return {
        "ref_id": "IfcStructuralCurveConnection|1",
        "geometry_type": "Edge",
        "geometry": [[0.0, 0.0, 0.0], [6.0, 0.0, 0.0]],
        "groupName": "CC_1",
        "stiffnesses": stiffnesses,
        "related_members": list(related),
    }


def _stiffness_by_node(springs, groups, mesh, cell_group):
    """The stiffnesses each cell of a group gets, by the x of its first node, from the planned groups."""
    places = {g["name"]: g["coordinates"] for g in groups if "coordinates" in g}
    members = {}  # planned group: x of the cells in it
    all_x = [mesh.points[c[0]][0] for b, i in zip(mesh.cells, mesh.cell_sets[cell_group]) for c in b.data[i]]
    for g in groups:
        if "intersec" in g:
            members[g["name"]] = [places[g["intersec"][0]][0]]
    for g in groups:
        if "diffe" in g:
            apart = [x for name in g["diffe"][1:] for x in members[name]]
            members[g["name"]] = [x for x in all_x if x not in apart]
    members.setdefault(cell_group, all_x)
    return {x: stiffnesses for group, stiffnesses in springs for x in members[group]}


def test_support_springs_take_the_length_of_each_node():
    mesh = _mesh()
    conn = _connection(K)
    data = {"members": [], "connections": [conn]}
    groups = plan_springs(data, mesh)
    by_node = _stiffness_by_node(conn["springs"], groups, mesh, "CC_1_0D")
    assert sorted(by_node) == list(XS)
    for x, length in zip(XS, LENGTHS):
        assert by_node[x] == pytest.approx(tuple(k * length for k in K))
    # The stiffness written along the connection sums to the stiffness by length times its length.
    assert sum(by_node[x][0] for x in XS) == pytest.approx(K[0] * 6.0)


def test_springs_to_a_member_take_the_length_of_their_connection_node():
    mesh = _mesh(member_nodes=True)
    rel = {"ref_id": "IfcRelConnectsStructuralMember|3", "springGroupName": "SM_2_1DS_CC_1", "stiffnesses": K}
    conn = _connection((0.0,) * 6, [rel])
    groups = plan_springs({"members": [], "connections": [conn]}, mesh)
    by_node = _stiffness_by_node(rel["springs"], groups, mesh, "SM_2_1DS_CC_1")
    for x, length in zip(XS, LENGTHS):
        assert by_node[x] == pytest.approx(tuple(k * length for k in K))
    assert conn["springs"] == [("CC_1_0D", (0.0,) * 6)]


def test_springs_without_the_mesh_are_refused(shells, tmp_path):
    project = Ifc2CA(ifc_file=shells.box(*shells.BOX_VARIANTS["ps"]))
    data = project.parse_model(project.get_models()[0])
    with pytest.raises(ValueError, match="need the mesh"):
        CommandFileConstructor(data).create_comm(tmp_path / "model.comm", cases=["LC"])


def test_a_quadratic_connection_is_refused_by_name():
    # Three-node segments: the end nodes and a middle node, whose share of the length is not half a segment.
    points = [(0.0, 0.0, 0.0), (3.0, 0.0, 0.0), (6.0, 0.0, 0.0)]
    cells = [("vertex", np.array([[0], [1], [2]])), ("line3", np.array([[0, 2, 1]]))]
    cell_sets = {"CC_1_0D": [np.arange(3), np.array([], dtype=int)], "CC_1": [np.array([], dtype=int), np.arange(1)]}
    mesh = meshlane.Mesh(np.array(points), cells, cell_sets=cell_sets)
    with pytest.raises(ValueError, match="CC_1 is meshed with segments of 3 nodes"):
        plan_springs({"members": [], "connections": [_connection(K)]}, mesh)
