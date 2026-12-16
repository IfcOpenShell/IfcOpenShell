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

"""A member that meets only part of a curve connection's line: a beam crossing it, a beam along a stretch of it, a
plate it runs past. The member's nodes are tied to the line's nodes where they meet, and the line's nodes that no
member meets are held in the directions the line's own condition leaves free. The analyses of such models are in
test_codeaster.py."""

import re

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import coupling_split_points, partial_line_relations
from ifc2ca.scriptCodeAster import CommandFileConstructor


def _data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _by_name(data, by_ref):
    names = {item["ref_id"]: item.get("Name") for item in data["members"] + data["connections"]}
    return {names[ref]: value for ref, value in by_ref.items()}


@pytest.mark.parametrize(
    "model, partial",
    [
        ("two_spans", {}),
        ("crossing", {"B": ["Beam"]}),
        ("sleeper", {"B": ["Beam"]}),
        ("propped", {"B": ["Beam"]}),
        ("plate", {}),
        ("plate_past", {"Edge 0": ["Plate"]}),
    ],
)
def test_the_members_that_meet_part_of_a_line_are_found(shells, model, partial):
    """A beam lying along the whole line, as the sleeper does, or a plate whose edge the line is, meets all of it."""
    ifc_file = {
        "two_spans": lambda: shells.two_spans(),
        "crossing": lambda: shells.two_spans(crossing=True),
        "sleeper": lambda: shells.two_spans(crossing=True, sleeper=True),
        "propped": lambda: shells.propped_beam(),
        "plate": lambda: shells.plate(),
        "plate_past": lambda: shells.plate(past=0.5),
    }[model]()
    data = _data(ifc_file)
    names = {item["ref_id"]: item.get("Name") for item in data["members"]}
    found = _by_name(data, partial_line_relations(data))
    assert {line: sorted(names[ref] for ref in refs) for line, refs in found.items()} == partial


@pytest.mark.parametrize("above", [0.0, 2.0e-6])
def test_a_line_is_split_where_a_beam_crosses_it(shells, above):
    data = _data(shells.two_spans(beside=above, crossing=True))
    points = _by_name(data, coupling_split_points(data))["B"]
    assert np.allclose(points, [(shells.SPANS_L, 0.0, above)], rtol=0.0, atol=1e-12)


def test_a_line_is_split_where_it_runs_past_a_plates_corners(shells):
    data = _data(shells.plate(past=0.5))
    points = _by_name(data, coupling_split_points(data))["Edge 0"]
    assert np.allclose(points, [(0.0, 0.0, 0.0), (shells.PLATE_A, 0.0, 0.0)], rtol=0.0, atol=1e-12)


def _comm(ifc_file, tmp_path):
    CommandFileConstructor(_data(ifc_file)).create_comm(tmp_path / "model.comm", cases=["LC"])
    return (tmp_path / "model.comm").read_text()


def _alone(comm):
    """The rows holding the line's nodes that no member meets, as the command file lists them."""
    found = re.search(r"alone_ties = \[\n(.*?)\n\]", comm, re.S)
    return [] if found is None else re.findall(r"'DDL_1': \('(\w+)',\)", found.group(1))


@pytest.mark.parametrize(
    "model, alone",
    [("crossing", ["DRX", "DRY", "DRZ"]), ("propped", []), ("plate_past", ["DRX", "DRY", "DRZ"]), ("plate", [])],
)
def test_the_nodes_no_member_meets_are_held_where_the_line_leaves_them_free(shells, tmp_path, model, alone):
    """A pinned line leaves its nodes free to turn; a fixed line holds them in every direction. The rows are kept
    only where the mesh has such nodes, which it does not where another member meets the whole line."""
    ifc_file = {
        "crossing": lambda: shells.two_spans(crossing=True),
        "propped": lambda: shells.propped_beam(),
        "plate_past": lambda: shells.plate(past=0.5),
        "plate": lambda: shells.plate(),
    }[model]()
    comm = _comm(ifc_file, tmp_path)
    assert _alone(comm) == alone
    assert ("alone_ties = [tie for tie in alone_ties if mesh.hasGroupOfNodes(" in comm) is bool(alone)


def test_a_beam_crossing_a_line_is_tied_to_the_lines_node_where_they_cross(shells, tmp_path):
    comm = _comm(shells.two_spans(crossing=True), tmp_path)
    data = _data(shells.two_spans(crossing=True))
    constructor = CommandFileConstructor({})
    line = next(constructor.getGroupName(c["ref_id"]) for c in data["connections"] if c.get("Name") == "B")
    beam = next(constructor.getGroupName(m["ref_id"]) for m in data["members"] if m.get("Name") == "Beam")
    pairs = re.findall(r"GROUP_NO_1 = \(([^)]*)\),\s*GROUP_NO_2 = \(([^)]*)\)", comm)
    tied = {
        (one.strip(" '"), two.strip(" '"))
        for ones, twos in pairs
        for one, two in zip(ones.split(","), twos.split(","))
        if one.strip()
    }
    assert (f"{beam}_1DC_{line}", f"{line}_1DC_{beam}") in tied
    assert not any(two == line for one, two in tied if one == f"{beam}_1DC_{line}")


def test_a_member_meeting_part_of_two_lines_takes_no_part_in_the_ties_where_it_is_not(shells):
    """Two line supports along a slab's edges meet at its corner, and a beam related to both crosses each away from
    the corner. Taken at the corner as well, the beam's ties there would stand for the slab's own, which would then
    be left out: the slab's rows at the corner are all kept, and one line's own row there, which the slab joining
    the two lines repeats, is left out."""
    b = shells.Builder("Corner")
    side = shells.FRAME_SIDE
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=side, YDim=side
    )
    beam = b.beam("Beam", (3, -1, 0), (-1, 3, 0), (0, 0, 1), profile)
    slab = b.panel("Slab", [(0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0)], (0, 0, 1), (1, 0, 0), 0.2)
    for name, end in (("X", (4, 0, 0)), ("Y", (0, 4, 0))):
        b.curve_connection(name, (0, 0, 0), end, (0, 0, 1), "dof:f,f,t,f,f,f", [(beam, "none"), (slab, "none")])
    data = _data(b.finish())
    CommandFileConstructor(data).prepare()
    for conn in data["connections"]:
        (rows,) = [rel["liaisons"] for rel in conn["related_members"] if "Surface" in rel["relating_member"]]
        assert rows["sans"] == [[] for _ in rows["names"]]
    assert sorted(sans for conn in data["connections"] for sans in conn["liaisons"]["sans"]) == [[], ["PT_1"]]
