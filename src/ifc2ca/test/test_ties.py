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

"""Where connections meet, each relation between the nodes there is written once.

The check is linear algebra, independent of how ifc2ca chooses the relations: at each corner, the relations
written there must be linearly independent (Code_Aster refuses a redundant one) and must imply every relation
of the model there (none is lost)."""

import ast
import re

import h5py
import meshlane
import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import GROUND, _redundant, coupling_split_points, model_tolerance
from ifc2ca.runtime import line_tie_occurrences, point_groups
from ifc2ca.scriptCodeAster import CommandFileConstructor

KINDS = {"T": ("dx", "dy", "dz"), "R": ("drx", "dry", "drz")}


def _construct(ifc_file, tmp_path):
    """The model's relations, and the node groups at the points where some are left out, by coordinates, as
    planned. That the command file defines the same groups is checked once, below."""
    project = Ifc2CA(ifc_file=ifc_file)
    data = project.parse_model(project.get_models()[0])
    return data, {point["coordinates"]: point["name"] for point in CommandFileConstructor(data).prepare()}


def test_the_command_file_defines_the_planned_point_groups(shells, tmp_path):
    planned = _construct(shells.box(*shells.BOX_VARIANTS["ff"]), tmp_path)[1]
    project = Ifc2CA(ifc_file=shells.box(*shells.BOX_VARIANTS["ff"]))
    data = project.parse_model(project.get_models()[0])
    CommandFileConstructor(data).create_comm(tmp_path / "model.comm", cases=["LC"])
    assert len(planned) == 8
    assert _point_groups((tmp_path / "model.comm").read_text()) == planned


def _point_groups(comm):
    """The node groups the command file defines at points, by coordinates."""
    groups = {}
    for name, x, y, z in re.findall(r"\('(PT_\d+)', \(([^,]+), ([^,]+), ([^)]+)\)\)", comm):
        groups[(float(x), float(y), float(z))] = name
    return groups


def _ends(conn):
    geometry = conn["geometry"]
    return [tuple(geometry)] if conn["geometry_type"] == "Vertex" else [tuple(geometry[0]), tuple(geometry[1])]


def _inside_line(point, conn):
    """Whether the point lies inside a curve connection's line, which then takes part there as if it ended there."""
    if conn["geometry_type"] != "Edge":
        return False
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    t = float(np.dot(np.subtract(point, a), b - a) / np.dot(b - a, b - a))
    return 1e-9 < t < 1.0 - 1e-9 and np.allclose(a + t * (b - a), point)


def _rows_at(data, point, group):
    """Every relation row at the point as (kind, vector over the nodes there, written there)."""
    here = [c for c in data["connections"] if any(np.allclose(point, p) for p in _ends(c)) or _inside_line(point, c)]
    entries = []  # (kind, {node: axis}, written)
    for conn in here:
        liaisons = conn["liaisons"]
        for i, name in enumerate(liaisons["names"]):
            written = liaisons["keep"][i] if conn["geometry_type"] == "Vertex" else group not in liaisons["sans"][i]
            entries.append((name, {("conn", conn["ref_id"]): np.array(liaisons["axes"][i])}, written))
        for rel in conn["related_members"]:
            if rel["eccentricity"]:
                continue
            liaisons = rel["liaisons"]
            for i, name in enumerate(liaisons["names"]):
                written = liaisons["keep"][i] if conn["geometry_type"] == "Vertex" else group not in liaisons["sans"][i]
                axis = np.array(liaisons["axes"][i])
                vector = {("member", rel["relating_member"]): axis, ("conn", conn["ref_id"]): -axis}
                entries.append((name, vector, written))
    return entries


def _matrix(entries, kind):
    nodes = sorted({node for name, vector, _ in entries if name in KINDS[kind] for node in vector})
    rows = []
    for name, vector, _ in entries:
        if name in KINDS[kind]:
            row = np.zeros(3 * len(nodes))
            for node, axis in vector.items():
                row[3 * nodes.index(node) : 3 * nodes.index(node) + 3] = axis
            rows.append(row)
    return np.array(rows).reshape(len(rows), 3 * len(nodes))


def _check_corners(data, groups, crossings=()):
    """Check the rows at every point where connections end, and at the crossings given."""
    points = []
    for p in [p for conn in data["connections"] for p in _ends(conn)] + list(crossings):
        if not any(np.allclose(p, q) for q in points):
            points.append(p)
    dropped = 0
    for point in points:
        group = next((name for coordinates, name in groups.items() if np.allclose(coordinates, point)), None)
        entries = _rows_at(data, point, group)
        for kind in KINDS:
            every = _matrix(entries, kind)
            written = _matrix([e for e in entries if e[2]], kind)
            rank_every = np.linalg.matrix_rank(every) if len(every) else 0
            rank_written = np.linalg.matrix_rank(written) if len(written) else 0
            assert rank_written == len(written), f"redundant relations written at {point} ({kind})"
            assert rank_written == rank_every, f"a relation is lost at {point} ({kind})"
            dropped += len(every) - len(written)
    return dropped


@pytest.mark.parametrize("variant", ["pp", "ff", "fp", "ps", "fs", "js", "jr"])
def test_the_box_corners_carry_each_relation_once(shells, variant, tmp_path):
    data, groups = _construct(shells.box(*shells.BOX_VARIANTS[variant]), tmp_path)
    # Each loop of ties leaves out one relation per axis it ties. At the 4 top corners the roof, two walls and
    # their three joints close a loop wherever the joints tie. At the 4 base corners two walls, their joint and
    # their supports close one through the ground where the supports are restrained, on translations, and on
    # rotations too where supports and joints both tie them.
    expected = {
        "pp": 3 * 4 + 3 * 4,  # translations, top and base
        "ff": 6 * 4 + 6 * 4,  # translations and rotations, top and base
        "fp": 6 * 4 + 3 * 4,  # top both; base translations only, the supports are pinned
        "ps": 3 * 4,  # top translations; sprung supports close no loop
        "fs": 6 * 4,  # top both
        "js": 0,  # sprung joints tie nothing
        "jr": 3 * 4 + 3 * 4,  # as pinned: the joints tie translations only
    }[variant]
    assert _check_corners(data, groups) == expected


@pytest.mark.parametrize(
    "joint, support",
    [
        ("pinned", "dof:t,t,t,t,f,f"),
        ("dof:t,t,t,t,f,f", "pinned"),
        ("dof:t,t,t,f,t,f", "fixed"),
        ("fixed", "dof:f,t,t,t,f,f"),
    ],
)
def test_relations_on_some_axes_are_written_once(shells, joint, support, tmp_path):
    data, groups = _construct(shells.box(joint, support), tmp_path)
    assert _check_corners(data, groups) > 0


@pytest.mark.parametrize("cross, dropped", [("through", 3), ("halves", 9)])
def test_two_line_supports_crossing_under_a_plate_tie_it_once_where_they_cross(shells, cross, dropped, tmp_path):
    """Two pinned line supports cross under the plate's centre, drawn through it as two lines or as four meeting
    there: the plate's node there is tied to each, and each line restrained, so the ties close a loop through the
    ground on translations, one per line past the first. At each of the plate's four corners two edge supports
    close one more."""
    data, groups = _construct(shells.plate(cross=cross), tmp_path)
    centre = (shells.PLATE_A / 2, shells.PLATE_A / 2, 0.0)
    assert any(np.allclose(centre, coordinates) for coordinates in groups)
    assert _check_corners(data, groups, [centre]) == 3 * 4 + dropped


def test_two_lines_crossing_are_split_where_they_cross(shells):
    project = Ifc2CA(ifc_file=shells.plate(cross="through"))
    data = project.parse_model(project.get_models()[0])
    names = {conn["ref_id"]: conn.get("Name") for conn in data["connections"]}
    split = {names[ref]: points for ref, points in coupling_split_points(data).items()}
    centre = [(shells.PLATE_A / 2, shells.PLATE_A / 2, 0.0)]
    assert np.allclose(split["Cross 0"], centre) and np.allclose(split["Cross 1"], centre)


def test_a_frame_needs_no_relation_left_out(portal_frame_path, tmp_path):
    data, groups = _construct(Ifc2CA(portal_frame_path).file, tmp_path)
    assert _check_corners(data, groups) == 0
    assert groups == {}


def test_relations_along_other_axes_that_together_repeat_others_are_left_out():
    """Two point supports meet at a point, both tied to one beam. The first restrains x and y; the second
    restrains one axis at 45 degrees between them, which the first already holds through the beam."""
    c = np.sqrt(0.5)
    beam, first, second = ("member", "beam"), ("conn", "first"), ("conn", "second")
    whole = {"names": ["dx", "dy", "dz"], "axes": [(1, 0, 0), (0, 1, 0), (0, 0, 1)]}
    first_rows = {"names": ["dx", "dy"], "axes": [(1, 0, 0), (0, 1, 0)]}
    second_rows = {"names": ["dx"], "axes": [(c, c, 0)]}
    edges = [
        (first, GROUND, first_rows, 0, True),
        (first, GROUND, first_rows, 1, True),
        (second, GROUND, second_rows, 0, True),
        (beam, first, whole, 0, True),
        (beam, first, whole, 1, True),
        (beam, first, whole, 2, True),
        (beam, second, whole, 0, True),
        (beam, second, whole, 1, True),
        (beam, second, whole, 2, True),
    ]
    assert [(rows["axes"][i], at_vertex) for rows, i, at_vertex in _redundant(edges)] == [((c, c, 0), True)]


def _comm(ifc_file, tmp_path):
    project = Ifc2CA(ifc_file=ifc_file)
    data = project.parse_model(project.get_models()[0])
    CommandFileConstructor(data).create_comm(tmp_path / "model.comm", cases=["LC"])
    return data, (tmp_path / "model.comm").read_text()


def test_a_point_group_holds_the_nodes_within_twice_the_tolerance():
    """As Code_Aster's envelope of a sphere whose radius and precision are the tolerance: nodes at the place or a
    hair from it, in any direction, and none further; a place without a node gets no group."""
    points = [(0.0, 0.0, 0.0), (1.9e-3, 0.0, 0.0), (0.0, 2.1e-3, 0.0), (0.0, 0.0, -1.5e-3), (5.0, 0.0, 0.0), (0, 7, 0)]
    places = [("PT_1", (0.0, 0.0, 0.0)), ("PT_2", (5.0, 0.0, 0.0)), ("PT_3", (9.0, 9.0, 9.0))]
    found, occurrences = point_groups(points, places, 3, 1.0e-3)
    assert found == {"PT_1": [0, 1, 3], "PT_2": [4]}
    assert occurrences == [
        {"NOM": name, "OPTION": "ENV_SPHERE", "POINT": place, "RAYON": 1.0e-3, "PRECISION": 1.0e-3}
        for name, place in places[:2]
    ]


@pytest.mark.parametrize("level, off, dimension", [(0.0, 0.0, 2), (3.0, 0.0, 2), (3.0, 2.0e-6, 3)])
def test_the_command_file_makes_the_group_at_each_point_on_the_mesh_it_reads(shells, tmp_path, level, off, dimension):
    """The nodes at each point are found on the mesh read, for the planning, and its group is made with the point
    as Code_Aster takes it: (x, y) on a mesh whose nodes all lie at one z, exactly, and (x, y, z) when a node is a
    hair off it."""
    data, comm = _comm(shells.plate(level=level), tmp_path)
    points = _point_groups(comm)
    assert len(points) == 4
    hair = 1.5 * model_tolerance(data)
    nodes = [at for at in points] + [(at[0], at[1] + hair, at[2]) for at in points] + [(2.0, 2.0, level - off)]
    mesh = type(
        "Mesh",
        (),
        {
            "getNumberOfNodes": lambda self: len(nodes),
            "getCoordinates": lambda self: type("Values", (), {"getValues": lambda self: sum(nodes, ())})(),
        },
    )()
    space = {"mesh": mesh}
    start = comm.index('"""Work the command file does')
    exec(comm[start : comm.index("\n)", comm.index("\npoint_nodes, node_groups = point_groups(")) + 2], space)
    assert space["point_nodes"] == {name: [i, i + 4] for i, name in enumerate(points.values())}
    assert [group["POINT"] for group in space["node_groups"]] == [at[:dimension] for at in points]


class _Mesh:
    """A mesh standing in for the one Code_Aster reads: every curve connection's node group holds the given number
    of nodes, evenly along its line from end to end, and the node group at each point those within the tolerance
    of it, as Code_Aster makes it."""

    def __init__(self, data, nodes, points_at, tolerance):
        points, self.groups = [], {}
        for c in data["connections"]:
            if c["geometry_type"] == "Edge":
                a, b = (np.array(p, dtype=float) for p in c["geometry"])
                start = len(points)
                points.extend(a + k / (nodes - 1) * (b - a) for k in range(nodes))
                self.groups[c["groupName"]] = list(range(start, len(points)))
        for at, name in points_at.items():
            self.groups[name] = np.flatnonzero(np.linalg.norm(np.array(points) - at, axis=1) <= tolerance).tolist()

    def nodes_of(self, name):
        return self.groups.get(name, [])


def _call(comm, start):
    """The arguments of a call the command file makes, from the line that starts it."""
    begin = comm.index(start)
    return ast.parse(comm[begin : comm.index("\n)", begin) + 2]).body[0].value.args


@pytest.mark.parametrize("nodes, written", [(2, False), (3, True)])
def test_a_tie_row_left_out_at_both_ends_of_a_line_of_two_nodes_is_not_written(shells, tmp_path, nodes, written):
    """A joint of the box meshed as one segment has both its nodes at corners where ties are written: a row
    left out at both corners holds no node, and the command file does not write it; with a node inside, it does.
    One command file serves both meshes."""
    data, comm = _comm(shells.box(*shells.BOX_VARIANTS["ff"]), tmp_path)
    planned = ast.literal_eval(_call(comm, "line_ties = line_tie_occurrences(")[0])
    mesh = _Mesh(data, nodes, _point_groups(comm), model_tolerance(data))
    both_ends = [pair for tie in planned for pair in tie["pairs"] if len(pair[2]) == 2]
    assert both_ends, "the precondition: some rows are left out at both ends of their joint"
    for tie in planned:
        kept = {
            pair
            for occurrence in line_tie_occurrences([tie], mesh.nodes_of)
            for pair in zip(occurrence["GROUP_NO_1"], occurrence["GROUP_NO_2"])
        }
        for group1, group2, sans in tie["pairs"]:
            assert ((group1, group2) in kept) is (written or len(sans) < 2)


@pytest.mark.parametrize(
    "model, planned",
    [
        ("plate", "point_nodes, node_groups = point_groups("),
        ("ff", "line_ties = "),
        ("ps", "line_springs, cell_groups = "),
    ],
)
def test_the_command_file_is_written_without_reading_a_mesh(shells, tmp_path, monkeypatch, model, planned):
    """What depends on the mesh, the command file works out on the one Code_Aster reads: writing it reads none."""

    def refused(*args, **kwargs):
        raise AssertionError("the command file read a mesh")

    monkeypatch.setattr(meshlane, "read", refused)
    monkeypatch.setattr(h5py, "File", refused)
    ifc_file = shells.plate() if model == "plate" else shells.box(*shells.BOX_VARIANTS[model])
    comm = _comm(ifc_file, tmp_path)[1]
    assert f"\n{planned}" in comm
