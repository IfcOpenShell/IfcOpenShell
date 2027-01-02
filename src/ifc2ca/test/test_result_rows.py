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

"""Rows read from a result file built by hand: reactions per support point, and unrounded member values."""

import meshlane
import numpy as np
import pytest

from ifc2ca import results

# Mesh nodes: at the origin a member node (0), the support's connection node (1) and a joint's connection node
# (2); at x = 1 a second member node (3) and a second support's connection node (4); at x = 2 a node of a third
# support (5), alone.
POINTS = np.array([[0, 0, 0], [0, 0, 0], [0, 0, 0], [1, 0, 0], [1, 0, 0], [2, 0, 0]], dtype=float)
GROUND, TIE, JOINT_TIE, SPRING, SHELL, LOAD = 7.0, 3.0, 2.0, 5.0, 11.0, 9.0


def _data():
    support = {"geometry_type": "Edge", "appliedCondition": {"Name": "pinned"}}
    return {
        "load_cases": [{"Name": "LC1"}],
        "load_combinations": [],
        "members": [],
        "connections": [
            {**support, "ref_id": "IfcStructuralCurveConnection|10", "Name": "Base A", "GlobalId": "A"},
            {**support, "ref_id": "IfcStructuralCurveConnection|11", "Name": "Base B", "GlobalId": "B"},
            {**support, "ref_id": "IfcStructuralPointConnection|12", "Name": "Post", "GlobalId": "C"},
            {"geometry_type": "Edge", "appliedCondition": None, "ref_id": "IfcStructuralCurveConnection|13"},
        ],
    }


def _result(reactions, forces):
    return meshlane.Mesh(
        POINTS,
        [],
        point_data={"REACTIONS": reactions, "NODAL_FORCES": forces},
        point_sets={"CC_10": np.array([1]), "CC_11": np.array([1, 4]), "PC_12": np.array([5])},
    )


def _fields():
    """Constraint forces (REAC_NODA) and nodal forces (FORC_NODA) in x at each node.

    At the origin: the ground holds the support's node with GROUND, which is tied to the member node with TIE, and
    the joint's node is tied to the member node with JOINT_TIE; each tie acts with opposite signs on its two nodes.
    The support's node also has a spring to the ground carrying SPRING, and the member node the shell's own force.
    """
    reactions, forces = np.zeros((6, 6)), np.zeros((6, 6))
    reactions[1, 0] = GROUND - TIE
    reactions[0, 0] = TIE - JOINT_TIE
    reactions[2, 0] = JOINT_TIE
    forces[1, 0] = SPRING
    forces[0, 0] = SHELL
    forces[3, 0] = -SHELL  # the shell's force at its other node: the element is in equilibrium
    reactions[4, 1] = 4.0
    forces[5, 2] = 6.0
    return reactions, forces


def _rows(reactions, forces):
    return results.reaction_rows(_result(reactions, forces), _data(), "LC", tolerance=1e-9)


def test_a_support_point_reacts_with_its_ground_restraint_less_its_spring():
    rows = _rows(*_fields())
    origin = next(row for row in rows if row["x"] == 0.0)
    # The ties cancel among the nodes at the point; the shell's force at the member node is not a reaction.
    assert origin["FX"] == pytest.approx(GROUND - SPRING)
    assert [origin[k] for k in ("FY", "FZ", "MX", "MY", "MZ")] == [0.0] * 5


def test_a_node_of_two_supports_counts_once():
    # Node 1 is in both bases' groups; its spring is subtracted once.
    point = next(p for p in results.support_points(_result(*_fields()), _data(), 1e-9) if p["coordinates"][0] == 0)
    assert point["support_nodes"] == [1]


def test_a_point_shared_by_two_supports_is_one_row_naming_both():
    rows = _rows(*_fields())
    assert len(rows) == 3
    origin = next(row for row in rows if row["x"] == 0.0)
    assert origin["item"] == "Base A; Base B" and origin["global_id"] == "A; B"


def test_a_sprung_point_reacts_through_its_spring():
    rows = _rows(*_fields())
    post = next(row for row in rows if row["item"] == "Post")
    assert post["FZ"] == pytest.approx(-6.0)


def test_the_totals_add_every_support_point():
    totals = results.totals(_rows(*_fields()))
    assert totals["LC1"] == pytest.approx([GROUND - SPRING, 4.0, -6.0])


def test_the_reactions_balance_the_applied_loads():
    (row,) = results.solution_equilibrium_rows(_result(*_fields()), _data(), "LC", tolerance=1e-9)
    assert [row[f"applied_{k}"] for k in ("FX", "FY", "FZ")] == pytest.approx([SPRING - GROUND, -4.0, 6.0])
    assert [row[f"residual_{k}"] for k in results.REACTIONS] == pytest.approx([0.0] * 6)
    assert row["relative_force"] == pytest.approx(0.0) and row["relative_moment"] == pytest.approx(0.0)
    assert results.solution_equilibrium_line(row).startswith(
        "Solution equilibrium LC1: applied (-2, -4, 6), reactions (2, 4, -6)"
    )


def test_a_support_point_left_out_shows_in_the_residual(monkeypatch):
    rows = _rows(*_fields())
    monkeypatch.setattr(results, "reaction_rows", lambda *args: [row for row in rows if row["item"] != "Post"])
    (row,) = results.solution_equilibrium_rows(_result(*_fields()), _data(), "LC", tolerance=1e-9)
    assert row["residual_FZ"] == pytest.approx(6.0)
    assert row["relative_force"] > 0.5


def test_reading_only_the_support_nodes_misses_the_ties():
    # The check of the method: the same sum over the support's own nodes alone gives GROUND - TIE - SPRING.
    reactions, forces = _fields()
    rows = _rows(reactions, forces)
    origin = next(row for row in rows if row["x"] == 0.0)
    assert origin["FX"] != pytest.approx(reactions[1, 0] - SPRING)


def test_a_support_with_an_eccentric_member_counts_the_far_end_of_its_link():
    # A fixed point at the origin (node 0) joined to a beam whose end is 1 above it (node 2) by a rigid link
    # ending at node 1. The ground holds node 0 with GROUND in x; the link carries LINK in x from node 1 to node 0
    # with the moment that balances it, and node 1 is tied to the beam's end with TIE.
    support = {"geometry_type": "Vertex", "appliedCondition": {"Name": "fixed"}, "Name": "Base", "GlobalId": "A"}
    data = {
        "load_cases": [{"Name": "LC1"}],
        "load_combinations": [],
        "members": [
            {
                "ref_id": "IfcStructuralCurveMember|30",
                "connections": [
                    {"related_connection": "IfcStructuralPointConnection|20", "eccentricity": {"point_on_member": 0}}
                ],
            }
        ],
        "connections": [{**support, "ref_id": "IfcStructuralPointConnection|20"}],
    }
    link = 5.0
    reactions, forces = np.zeros((3, 6)), np.zeros((3, 6))
    reactions[0, 0], reactions[0, 4] = GROUND + link, link
    reactions[1, 0] = -link + TIE
    reactions[2, 0] = -TIE
    result = meshlane.Mesh(
        np.array([[0, 0, 0], [0, 0, 1], [0, 0, 1]], dtype=float),
        [],
        point_data={"REACTIONS": reactions, "NODAL_FORCES": forces},
        point_sets={"PC_20": np.array([0]), "PC_20_0DC_CM_30": np.array([1])},
    )
    (row,) = results.reaction_rows(result, data, "LC", tolerance=1e-9)
    assert [row[k] for k in results.REACTIONS] == pytest.approx([GROUND, 0.0, 0.0, 0.0, 0.0, 0.0])


def _line_on_springs(condition, orientation=((1, 0, 0), (0, 1, 0), (0, 0, 1))):
    """A line support from x = 0 to 1, its nodes 0 and 1, joined by springs in z to the beam along it, nodes 2 and 3, which
    carries LOAD at x = 0, and its data. The ground holds the support there with GROUND in z. Each of its nodes stands
    for half the line."""
    support = {"geometry_type": "Edge", "ref_id": "IfcStructuralCurveConnection|10", "Name": "Line", "GlobalId": "A"}
    relation = {
        "related_connection": support["ref_id"],
        "eccentricity": None,
        "appliedCondition": {"dx": True, "dz": 5e3},
    }
    data = {
        "load_cases": [{"Name": "LC1"}],
        "load_combinations": [],
        "members": [{"ref_id": "IfcStructuralCurveMember|30", "connections": [relation]}],
        "connections": [{**support, "appliedCondition": condition, "orientation": orientation}],
    }
    reactions, forces, displacements = np.zeros((4, 6)), np.zeros((4, 6)), np.zeros((4, 6))
    reactions[0, 2] = GROUND
    forces[0, 2], forces[2, 2] = LOAD, -LOAD
    displacements[0] = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    result = meshlane.Mesh(
        np.array([[0, 0, 0], [1, 0, 0], [0, 0, 0], [1, 0, 0]], dtype=float),
        [("line", np.array([[0, 1], [2, 3]]))],
        point_data={"REACTIONS": reactions, "NODAL_FORCES": forces, "MODEL_DISP": displacements},
        point_sets={"CC_10": np.array([0, 1])},
        cell_data={"cell_tags": [np.array([-1, -2])]},
    )
    result.cell_tags = {-1: ["CC_10"], -2: ["CM_30"]}
    return result, data


def test_a_support_joined_to_a_member_by_springs_reacts_with_its_ground_restraint():
    """The internal force of the support's node is that of the springs joining it to the beam, and is not a spring's to
    the ground."""
    rows = results.reaction_rows(*_line_on_springs({"Name": "fixed", "dz": True}), "LC", tolerance=1e-9)
    assert [rows[0][k] for k in results.REACTIONS] == pytest.approx([0, 0, GROUND, 0, 0, 0])
    assert [rows[1][k] for k in results.REACTIONS] == [0.0] * 6


def test_a_support_on_springs_joined_by_springs_reacts_with_its_stiffness_times_its_displacement():
    """The support's own x, y and z are global y, z and x, and each of its nodes stands for half the line."""
    condition = {"Name": "line", **dict(zip(("dx", "dy", "dz", "drx", "dry", "drz"), (1e2, 2e2, 3e2, 4e2, 5e2, 6e2)))}
    axes = ((0, 1, 0), (0, 0, 1), (1, 0, 0))
    rows = results.reaction_rows(*_line_on_springs(condition, axes), "LC", tolerance=1e-9)
    springs = [3e2 * 0.1, 1e2 * 0.2, 2e2 * 0.3, 6e2 * 0.4, 4e2 * 0.5, 5e2 * 0.6]
    expected = [-force / 2 for force in springs]
    expected[2] += GROUND
    assert [rows[0][k] for k in results.REACTIONS] == pytest.approx(expected)


def test_a_sprung_line_without_segments_in_the_result_file_is_refused_by_name():
    result, data = _line_on_springs({"Name": "line", "dz": 1e3})
    result.cell_tags = {-1: ["CC_11"], -2: ["CM_30"]}
    with pytest.raises(ValueError, match="no segments of CC_10"):
        results.support_points(result, data, 1e-9)


def test_member_values_are_not_rounded():
    member = {
        "ref_id": "IfcStructuralCurveMember|1",
        "Name": "Beam",
        "GlobalId": "M",
        "geometry_type": "Edge",
        "origin": [0.0, 0.0, 0.0],
    }
    displacements = np.zeros((2, 6))
    displacements[1] = [2.5e-5, -1.23456789e-7, 3.0e-3, 1e-9, 0.0, 0.0]
    result = meshlane.Mesh(
        np.array([[0, 0, 0], [0.12345678, 0, 0]], dtype=float),
        [("line", np.array([[0, 1]]))],
        point_data={"MODEL_DISP": displacements},
        cell_data={"cell_tags": [np.array([-1])]},
    )
    result.cell_tags = {-1: ["CM_1"]}
    data = {"load_cases": [{"Name": "LC1"}], "members": [member], "connections": []}
    rows = results.member_rows(result, data, "LC", "Displacements")
    far = next(row for row in rows if row["node"] == 1)
    assert far["s"] == 0.12345678
    assert [far[k] for k in ("DX", "DY", "DZ", "DRX")] == [2.5e-5, -1.23456789e-7, 3.0e-3, 1e-9]
    assert far["case"] == "LC1" and far["item"] == "Beam" and far["global_id"] == "M"


def _slab():
    """A result file of one quadrangle of a slab, with its displacements, and the slab's data."""
    member = {
        "ref_id": "IfcStructuralSurfaceMember|2",
        "Name": "Slab",
        "GlobalId": "S",
        "geometry_type": "Face",
        "origin": [0.0, 0.0, 0.0],
        "orientation": np.eye(3).tolist(),
    }
    displacements = np.zeros((4, 6))
    displacements[:, 2] = [0.0, -1e-5, -2e-5, -3e-5]
    result = meshlane.Mesh(
        np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=float),
        [("quad", np.array([[0, 1, 2, 3]]))],
        point_data={"MODEL_DISP": displacements},
        cell_data={"cell_tags": [np.array([-1])]},
    )
    result.cell_tags = {-1: ["SM_2"]}
    data = {"load_cases": [{"Name": "LC1"}], "members": [member], "connections": []}
    return result, data


def test_a_surface_meshed_with_quadrangles_only_has_rows():
    rows = results.member_rows(*_slab(), "LC", "Displacements")
    assert [row["DZ"] for row in rows] == [0.0, -1e-5, -2e-5, -3e-5]
    assert [(row["u"], row["v"]) for row in rows] == [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def _read_rows():
    """Rows as Ifc2CA.read_results gives them: the slab's displacements, the reactions and the equilibrium check,
    each read from its result file, for LC1 and, the same values under another name, LC2."""
    rows = results.member_rows(*_slab(), "LC", "Displacements")
    rows += _rows(*_fields())
    rows += results.solution_equilibrium_rows(_result(*_fields()), _data(), "LC", tolerance=1e-9)
    return rows + [{**row, "case": "LC2"} for row in rows]


def _unnested(data: dict) -> list[dict]:
    """The rows back from the nested form, item by item, each item's values in the order of its lists."""
    rows = []
    for field, cases in data.items():
        for case, entries in cases.items():
            if not all(isinstance(entry, dict) for entry in entries.values()):
                rows.append({"result": field, "case": case, **entries})  # a check: its values
                continue
            for global_id, item in entries.items():
                columns = [column for column in item if column != "item"]
                for values in zip(*(item[column] for column in columns), strict=True):
                    named = {"result": field, "case": case, "item": item["item"], "global_id": global_id}
                    rows.append(named | dict(zip(columns, values, strict=True)))
    return rows


def _grouped(rows: list[dict]) -> list[dict]:
    """The rows grouped by field, case and item, keeping their order inside each group."""
    return sorted(rows, key=lambda row: (row["result"], row["case"], row.get("global_id") or ""))


def test_the_nested_results_hold_every_value_of_the_rows_in_its_place():
    rows = _read_rows()
    data = results.nested_rows(rows)
    assert _grouped(_unnested(data)) == _grouped(rows)
    assert len(_unnested(data)) == len(rows) == 2 * (4 + 3 + 1)
    # Indexing by field, case, GlobalId and column, in node order.
    assert data["Displacements"]["LC2"]["S"]["item"] == "Slab"
    assert data["Displacements"]["LC1"]["S"]["DZ"] == [0.0, -1e-5, -2e-5, -3e-5]
    assert data["Displacements"]["LC1"]["S"]["u"] == [0.0, 1.0, 1.0, 0.0]
    assert data["Reactions"]["LC1"]["A; B"]["item"] == "Base A; Base B"
    assert data["Reactions"]["LC1"]["C"]["FZ"] == [pytest.approx(-6.0)]
    assert data["SolutionEquilibrium"]["LC1"]["relative_force"] == pytest.approx(0.0)


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda rows: rows.append({**rows[0], "global_id": None}), "has no GlobalId"),
        (lambda rows: rows.append({**rows[0], "item": "Other"}), "differ in their item or columns"),
        (lambda rows: rows.append({**rows[0], "extra": 1.0}), "differ in their item or columns"),
        (lambda rows: rows.append(dict(rows[7])), "Two SolutionEquilibrium rows of LC1"),
    ],
)
def test_rows_the_nested_results_cannot_keep_apart_are_refused(change, message):
    rows = _read_rows()
    assert rows[7]["result"] == "SolutionEquilibrium" and rows[7]["case"] == "LC1"
    change(rows)
    with pytest.raises(ValueError, match=message):
        results.nested_rows(rows)
