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

"""A stiffness by length on a curve connection becomes, at each node, that stiffness times the node's length,
measured by the command file on the mesh it reads."""

import numpy as np
import pytest
from fake_mesh import FakeMesh

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import plan_springs
from ifc2ca.runtime import line_spring_occurrences
from ifc2ca.scriptCodeAster import CommandFileConstructor

# A connection along x from 0 to 6 in three segments of 1, 2 and 3, so that its four nodes stand for
# 0.5, 1.5, 2.5 and 1.5.
XS = (0.0, 1.0, 3.0, 6.0)
LENGTHS = (0.5, 1.5, 2.5, 1.5)
K = (1.0e6, 2.0e6, 3.0e6, 0.0, 0.0, 4.0e5)


class _Mesh(FakeMesh):
    """A mesh as the command file sees it: the connection's nodes 0 to 3, a point cell at each (cells 0 to 3) and
    its segments (cells 4 to 6); then a member's nodes 4 to 7 at the same places, each joined to its connection
    node by a zero-length segment (cells 7 to 10)."""

    def __init__(self, xs=XS):
        n = len(xs)
        connectivity = [[i] for i in range(n)]
        connectivity += [[i, i + 1] for i in range(n - 1)]
        connectivity += [[i, i + n] for i in range(n)]
        cell_groups = {
            "CC_1_0D": list(range(n)),
            "CC_1": list(range(n, 2 * n - 1)),
            "SM_2_1DS_CC_1": list(range(2 * n - 1, 3 * n - 1)),
        }
        super().__init__([(x, 0.0, 0.0) for x in xs] * 2, connectivity=connectivity, cell_groups=cell_groups)

    def occurrences(self, springs):
        cells_of = self.cell_groups.__getitem__
        occurrences, groups = line_spring_occurrences(self.points, self.connectivity, cells_of, springs)
        self.made = groups
        self.make_cell_groups(groups)
        return occurrences

    def by_node(self, occurrences):
        """The stiffnesses each cell gets, by the x of its first node."""
        return {
            float(self.points[self.connectivity[cell][0]][0]): occurrence["VALE"]
            for occurrence in occurrences
            for cell in self.cell_groups[occurrence["GROUP_MA"][0]]
        }


def _connection(stiffnesses, related=()):
    return {
        "ref_id": "IfcStructuralCurveConnection|1",
        "geometry_type": "Edge",
        "geometry": [[0.0, 0.0, 0.0], [6.0, 0.0, 0.0]],
        "groupName": "CC_1",
        "stiffnesses": stiffnesses,
        "related_members": list(related),
    }


@pytest.mark.parametrize("sign", [1, -1])
def test_support_springs_take_the_length_of_each_node(sign):
    """A negative stiffness as any other."""
    stiffness = tuple(sign * k for k in K)
    conn = _connection(stiffness)
    springs = plan_springs({"members": [], "connections": [conn]})
    assert springs == [{"cells": "CC_1_0D", "line": "CC_1", "CARA": "K_TR_D_N", "VALE": stiffness}]
    assert conn["springs"] == []
    mesh = _Mesh()
    occurrences = mesh.occurrences(springs)
    assert {occurrence["CARA"] for occurrence in occurrences} == {"K_TR_D_N"}
    by_node = mesh.by_node(occurrences)
    assert sorted(by_node) == list(XS)
    for x, length in zip(XS, LENGTHS):
        assert by_node[x] == pytest.approx(tuple(k * length for k in stiffness))
    # The stiffness written along the connection sums to the stiffness by length times its length.
    assert sum(by_node[x][0] for x in XS) == pytest.approx(stiffness[0] * 6.0)


def test_springs_to_a_member_take_the_length_of_their_connection_node():
    rel = {
        "ref_id": "IfcRelConnectsStructuralMember|3",
        "relating_member": "IfcStructuralSurfaceMember|2",
        "springGroupName": "SM_2_1DS_CC_1",
        "stiffnesses": K,
    }
    conn = _connection((0.0,) * 6, [rel])
    springs = plan_springs({"members": [], "connections": [conn]})
    assert springs == [{"cells": "SM_2_1DS_CC_1", "line": "CC_1", "CARA": "K_TR_D_L", "VALE": K}]
    # The connection's point cells, without springs to the ground, are written as they are.
    assert conn["springs"] == [("CC_1_0D", (0.0,) * 6)]
    mesh = _Mesh()
    by_node = mesh.by_node(mesh.occurrences(springs))
    for x, length in zip(XS, LENGTHS):
        assert by_node[x] == pytest.approx(tuple(k * length for k in K))


def test_springs_to_a_member_on_part_of_the_line_take_the_length_it_lies_on():
    """The member lies on the line from x = 0 to 3 and crosses it at 6: the segment from 3 to 6 counts for none of
    its nodes, and its spring where it crosses is zero."""
    spring = {"cells": "SM_2_1DS_CC_1", "line": "CC_1", "CARA": "K_TR_D_L", "VALE": K}
    spring["stretches"] = [((0.0, 0.0, 0.0), (3.0, 0.0, 0.0))]
    mesh = _Mesh()
    by_node = mesh.by_node(mesh.occurrences([spring]))
    for x, length in zip(XS, (0.5, 1.5, 1.0, 0.0)):
        assert by_node[x] == pytest.approx(tuple(k * length for k in K))


def test_a_member_lying_on_part_of_a_line_gets_the_stretches_it_lies_on(shells):
    """A beam crossing a line support that a second beam lies along: the crossing beam lies on no stretch of it,
    and the second beam on all of it."""
    ifc_file = shells.two_spans(crossing=True, sleeper=True)
    for rel in ifc_file.by_type("IfcRelConnectsStructuralMember"):
        if rel.RelatedStructuralConnection.Name == "B":
            condition = ifc_file.createIfcBoundaryEdgeCondition(
                "Spring", *[ifc_file.createIfcModulusOfLinearSubgradeReactionMeasure(1.0e6)] * 3, *[None] * 3
            )
            rel.AppliedCondition = condition
    project = Ifc2CA(ifc_file=ifc_file)
    data = project.parse_model(project.get_models()[0])
    CommandFileConstructor(data).prepare()
    names = {member["ref_id"]: member["Name"] for member in data["members"]}
    springs = plan_springs(data)
    by_member = {
        names[rel["relating_member"]]: spring
        for conn in data["connections"]
        for rel in conn["related_members"]
        for spring in springs
        if spring["cells"] == rel["springGroupName"]
    }
    assert by_member["Beam"]["stretches"] == []
    assert "stretches" not in by_member["Sleeper"]


@pytest.mark.parametrize(
    "order, picks",
    [
        # The end cells apart in the group: a pick of each, and their union.
        ([2, 0, 3, 4, 1], [("TK_1_1", 2, 2), ("TK_1_2", 4, 4)]),
        # The end cells next to each other in the group: one pick of both.
        ([0, 4, 1, 2, 3], [("TK_1", 1, 2)]),
    ],
)
def test_the_most_common_length_keeps_the_group_and_another_length_gets_the_cells_picked_from_it(order, picks):
    """DEFI_GROUP takes no list of cells: the cells of another length are picked by their positions in the
    spring's group, as the mesh lists it."""
    # Four segments of 1: the end nodes stand for 0.5 and the three inner ones for 1.
    mesh = _Mesh((0.0, 1.0, 2.0, 3.0, 4.0))
    mesh.cell_groups["CC_1_0D"] = order
    occurrences = mesh.occurrences([{"cells": "CC_1_0D", "line": "CC_1", "CARA": "K_TR_D_N", "VALE": K}])
    assert [occurrence["GROUP_MA"] for occurrence in occurrences] == [("TK_1",), ("TK_2",)]
    assert sorted(mesh.cell_groups["TK_1"]) == [0, 4] and sorted(mesh.cell_groups["TK_2"]) == [1, 2, 3]
    assert [occurrence["VALE"][0] for occurrence in occurrences] == pytest.approx([0.5 * K[0], K[0]])
    made = [{"NOM": name, "GROUP_MA": "CC_1_0D", "NUME_INIT": first, "NUME_FIN": last} for name, first, last in picks]
    if len(picks) > 1:
        made.append({"NOM": "TK_1", "UNION": tuple(name for name, *_ in picks)})
    assert mesh.made == made + [{"NOM": "TK_2", "DIFFE": ("CC_1_0D", "TK_1")}]
    # A line of one segment: both nodes stand for half of it, and the connection's group is used as it is.
    mesh = _Mesh((0.0, 2.0))
    (occurrence,) = mesh.occurrences([{"cells": "CC_1_0D", "line": "CC_1", "CARA": "K_TR_D_N", "VALE": K}])
    assert occurrence["GROUP_MA"] == ("CC_1_0D",) and occurrence["VALE"] == pytest.approx(K)
    assert mesh.made == []


def test_a_quadratic_connection_is_refused_by_name():
    # A three-node segment: the end nodes and a middle node, whose share of the length is not half a segment.
    points = [(0.0, 0.0, 0.0), (3.0, 0.0, 0.0), (6.0, 0.0, 0.0)]
    connectivity = [[0], [1], [2], [0, 2, 1]]
    groups = {"CC_1_0D": [0, 1, 2], "CC_1": [3]}
    with pytest.raises(ValueError, match="CC_1 is meshed with segments of 3 nodes"):
        line_spring_occurrences(
            points,
            connectivity,
            groups.__getitem__,
            [{"cells": "CC_1_0D", "line": "CC_1", "CARA": "K_TR_D_N", "VALE": K}],
        )


def _command_file(ifc_file, tmp_path):
    """The command file of a model, and its data once written."""
    project = Ifc2CA(ifc_file=ifc_file)
    data = project.parse_model(project.get_models()[0])
    path = tmp_path / "model.comm"
    CommandFileConstructor(data).create_comm(path, ["LC"])
    return "".join(path.read_text().split()), data


@pytest.mark.parametrize("arm", [0.0, 0.5])
def test_the_springs_of_a_member_at_a_point_connection_are_written(shells, tmp_path, arm):
    """On the segment between the member and the connection, or the end of an eccentric relationship's rigid arm, in
    the axes of the relationship: a column's own x is vertical and its y is across global x."""
    text, data = _command_file(shells.sprung_column(arm), tmp_path)
    base = next(conn for conn in data["connections"] if conn["Name"] == "Base")
    (segment,) = [rel["springGroupName"] for rel in base["related_members"]]
    assert segment.startswith("CM_") and "_1DS_PC_" in segment
    stiffnesses = f"(0.0,0.0,0.0,0.0,{shells.SWAY_KY},{shells.SWAY_KZ})"
    assert f"GROUP_MA=('{segment}',),PHENOMENE='MECANIQUE',MODELISATION='DIS_TR'" in text
    assert f"GROUP_MA=('{segment}',),CARA='K_TR_D_L',VALE={stiffnesses},REPERE='LOCAL'" in text
    axes = text.split(f"GROUP_MA=('{segment}',),CARA='VECT_X_Y',VALE=(")[1].split(")")[0]
    assert [float(v) for v in axes.split(",")] == pytest.approx([0, 0, 1, 0, -1, 0])


def test_the_axes_of_a_relationships_condition_are_given_along_the_members_own(shells):
    """A column whose own x is up, y along global -y and z along global x, and a condition turned a quarter about that x:
    its y is the column's z and its z the column's -y."""
    project = Ifc2CA(ifc_file=shells.sprung_column(turned=True))
    data = project.parse_model(project.get_models()[0])
    (column,) = data["members"]
    assert np.array(column["orientation"]) == pytest.approx(np.array([[0, 0, 1], [0, -1, 0], [1, 0, 0]]))
    (foot,) = [rel for rel in column["connections"] if isinstance(rel["appliedCondition"]["dry"], float)]
    assert np.array(foot["orientation"]) == pytest.approx(np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]]))


def test_a_relationship_without_springs_gets_none_at_a_point_connection(shells, tmp_path):
    text, data = _command_file(shells.hinged_frame(), tmp_path)
    assert all(rel["springGroupName"] is None for conn in data["connections"] for rel in conn["related_members"])
    assert "K_TR_D_L" not in text and "_1DS_" not in text


@pytest.mark.parametrize("spring", ["rotspring:1e7", "rotspring:-1e7"])
def test_a_point_connection_reached_by_springs_alone_is_not_restrained(shells, tmp_path, caplog, spring):
    """A knee whose members both turn on springs: restrained in rotation, each spring would hold its member to the
    ground."""
    ifc_file = shells.hinged_frame(column=spring)
    conditions = {condition.Name: condition for condition in ifc_file.by_type("IfcBoundaryNodeCondition")}
    for rel in ifc_file.by_type("IfcRelConnectsStructuralMember"):
        if rel.AppliedCondition == conditions["pinned"]:
            rel.AppliedCondition = conditions[spring]
    _, data = _command_file(ifc_file, tmp_path)
    (knee,) = [conn for conn in data["connections"] if conn["Name"] == "Knee"]
    assert knee["free_directions"] == [] and knee["liaisons"]["names"] == []
    warnings = [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]
    assert len(warnings) == ("-" in spring) and all("negative stiffness" in warning for warning in warnings)


@pytest.mark.parametrize("joined", [False, True])
def test_a_negative_stiffness_is_written_and_named(shells, tmp_path, caplog, joined):
    """It reaches its direction, as any spring does, and is no restraint. The warning gives the value in the file, as a
    file may still write -1 for rigid, as IFC2X3 did."""
    ifc_file = shells.cantilever_on_a_spring(joined)
    stiffness = shells.SPRING_SHARE * 3 * shells.CONCRETE["E"] * shells.SPRING_SIDE**4 / 12 / shells.SPRING_L**3
    _, data = _command_file(ifc_file, tmp_path)
    (tip,) = [conn for conn in data["connections"] if conn["Name"] == "Tip"]
    (relation,) = tip["related_members"]
    assert (relation if joined else tip)["stiffnesses"] == pytest.approx((0, 0, stiffness, 0, 0, 0))
    assert tip["free_directions"] == []
    (message,) = [record.getMessage() for record in caplog.records if "negative stiffness" in record.getMessage()]
    where = f"IfcStructuralPointConnection #{tip['id']} 'Tip': TranslationalStiffnessZ {stiffness:g}"
    assert message.endswith("'Beam' to " + where if joined else ":\n" + where)


def test_minus_one_is_no_rigid_support(shells, tmp_path, caplog):
    """IFC4 gives -1 no meaning of its own: a stiffness of -1 N/m holds nothing, and the warning says how to state a
    rigid direction."""
    ifc_file = shells.cantilever_on_a_spring()
    (condition,) = [c for c in ifc_file.by_type("IfcBoundaryNodeCondition") if c.Name != "fixed"]
    condition.TranslationalStiffnessZ = ifc_file.create_entity("IfcLinearStiffnessMeasure", -1.0)
    _, data = _command_file(ifc_file, tmp_path)
    (tip,) = [conn for conn in data["connections"] if conn["Name"] == "Tip"]
    assert tip["stiffnesses"][2] == -1.0 and tip["liaisons"]["names"] == []
    assert "IFC4 states as true" in caplog.text and "TranslationalStiffnessZ -1" in caplog.text


def test_a_negative_stiffness_over_a_surface_is_named_as_one_not_written(shells, tmp_path, caplog):
    """The springs of surface connections are not written, which their own warning says."""
    b = shells.Builder("Slab on the ground")
    corners = [(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)]
    slab = b.panel("Slab", corners, (0, 0, 1), (1, 0, 0), 0.2)
    b.surface_connection("Ground", corners, (0, 0, 1), (1, 0, 0), "dof:t,t,k=-1,f,f,f", [(slab, "none")])
    _command_file(b.finish(), tmp_path)
    (message,) = [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]
    assert "does not write the springs of surface connections" in message


def test_the_command_file_works_out_the_springs_on_the_mesh_it_reads(shells, tmp_path):
    project = Ifc2CA(ifc_file=shells.box(*shells.BOX_VARIANTS["ps"]))
    data = project.parse_model(project.get_models()[0])
    CommandFileConstructor(data).create_comm(tmp_path / "model.comm", cases=["LC"])
    comm = (tmp_path / "model.comm").read_text()
    assert "def line_spring_occurrences(" in comm and "line_springs, cell_groups = line_spring_occurrences(" in comm
    assert "+ tuple(_F(**spring) for spring in line_springs)" in comm
    # Every group the command file makes is made in one call, which takes on a large mesh as long as many groups,
    # and none is searched for by place over the whole mesh.
    assert comm.count("DEFI_GROUP(") == 1 and "setGroupOf" not in comm and "'SPHERE'" not in comm
