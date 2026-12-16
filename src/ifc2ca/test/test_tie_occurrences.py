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

"""Tie rows of the same equation share one LIAISON_GROUP occurrence, which Code_Aster pairs node to node by
position, only where that pairing cannot mistake one node for another."""

from ifc2ca.scriptCodeAster import CommandFileConstructor

TOLERANCE = 1.0


def _point(name, at, relations=(), support=None):
    """A point connection at `at`, tied whole along x by each relation (member, eccentric), and restrained along
    `support`, an axis, if given."""
    axis = (1.0, 0.0, 0.0)
    conn = {
        "geometry_type": "Vertex",
        "geometry": list(at),
        "groupName": name,
        "liaisons": {"coeffs": [], "dofs": [], "groupNames": (name,) * 3, "keep": [], "sans": []},
        "related_members": [],
    }
    if support:
        conn["liaisons"].update(coeffs=[support], dofs=[("DX", "DY", "DZ")], keep=[True], sans=[[]])
    for member, eccentric in relations:
        group2 = f"{name}_0DC_{member}" if eccentric else name
        conn["related_members"].append(
            {
                "eccentricity": eccentric,
                "liaisons": {
                    "coeffs": [axis + tuple(-v for v in axis)],
                    "dofs": [("DX", "DY", "DZ") * 2],
                    "groupNames": (f"{member}_0DC_{name}",) * 3 + (group2,) * 3,
                    "keep": [True],
                    "sans": [[]],
                },
            }
        )
    return conn


def _ties(*connections):
    return CommandFileConstructor({})._ties(list(connections), TOLERANCE)


def test_the_same_equation_at_connections_apart_is_one_occurrence_without_its_zero_terms():
    ties = _ties(_point("PC_1", (0, 0, 0), [("CM_1", False)]), _point("PC_2", (10, 0, 0), [("CM_2", False)]))
    assert ties == [
        {
            "groups1": ["CM_1_0DC_PC_1", "CM_2_0DC_PC_2"],
            "groups2": ["PC_1", "PC_2"],
            "sans": (),
            "pairs": [("CM_1_0DC_PC_1", "PC_1", ()), ("CM_2_0DC_PC_2", "PC_2", ())],
            "side1": (("DX", 1.0),),
            "side2": (("DX", -1.0),),
        }
    ]


def test_two_relations_at_one_connection_are_two_occurrences():
    # Both members' nodes lie where the connection's node lies: in one occurrence each would be paired with it.
    ties = _ties(_point("PC_1", (0, 0, 0), [("CM_1", False), ("CM_2", False)]))
    assert [tie["groups1"] for tie in ties] == [["CM_1_0DC_PC_1"], ["CM_2_0DC_PC_1"]]


def test_connections_within_the_tolerance_are_apart_in_occurrences():
    ties = _ties(_point("PC_1", (0, 0, 0), [("CM_1", False)]), _point("PC_2", (1.5, 0, 0), [("CM_2", False)]))
    assert len(ties) == 2


def test_an_eccentric_relation_has_an_occurrence_of_its_own():
    # The member's node is at the end of its rigid arm, away from the connection.
    ties = _ties(_point("PC_1", (0, 0, 0), [("CM_1", True)]), _point("PC_2", (10, 0, 0), [("CM_2", True)]))
    assert [tie["groups2"] for tie in ties] == [["PC_1_0DC_CM_1"], ["PC_2_0DC_CM_2"]]


def test_a_support_ties_its_own_nodes_and_an_equation_is_negated_exactly_to_read_the_same():
    ties = _ties(
        _point("PC_1", (0, 0, 0), support=(0.0, -1.0, 0.0)),
        _point("PC_2", (10, 0, 0), support=(0.0, 1.0, 0.0)),
    )
    assert ties == [
        {
            "groups1": ["PC_1", "PC_2"],
            "groups2": ["PC_1", "PC_2"],
            "sans": (),
            "pairs": [("PC_1", "PC_1", ()), ("PC_2", "PC_2", ())],
            "side1": (("DY", 1.0),),
            "side2": (("DY", 0.0),),
        }
    ]
