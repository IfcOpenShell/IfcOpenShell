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

import re

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import GROUND, _redundant, coupling_split_points, is_flat, model_tolerance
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
    for name, x, y, z in re.findall(
        r"NOM = '(PT_\d+)', OPTION = 'ENV_SPHERE', POINT = \(([^,]+), ([^,]+), ([^)]+)\)", comm
    ):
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


def test_a_flat_model_gives_its_points_in_the_plane(shells, tmp_path):
    # Code_Aster takes a mesh whose nodes all lie at one z as plane, and refuses a point with three coordinates.
    project = Ifc2CA(ifc_file=shells.plate())
    data = project.parse_model(project.get_models()[0])
    CommandFileConstructor(data).create_comm(tmp_path / "plate.comm", cases=["LC"])
    points = re.findall(r"POINT = \(([^)]*)\)", (tmp_path / "plate.comm").read_text())
    assert len(points) == 4 and all(len(p.split(",")) == 2 for p in points)


class _Mesh:
    """A mesh standing in for the MED file: every curve connection's node group holds the given number of nodes,
    evenly along its line from end to end."""

    def __init__(self, data, nodes):
        constructor = CommandFileConstructor({})
        points, self.point_sets = [], {}
        for c in data["connections"]:
            if c["geometry_type"] == "Edge":
                a, b = (np.array(p, dtype=float) for p in c["geometry"])
                start = len(points)
                points.extend(a + k / (nodes - 1) * (b - a) for k in range(nodes))
                self.point_sets[constructor.getGroupName(c["ref_id"])] = list(range(start, len(points)))
        self.points = np.array(points)


def _edge_rows(data):
    for conn in data["connections"]:
        if conn["geometry_type"] == "Edge":
            yield conn["liaisons"]
            for rel in conn["related_members"]:
                yield rel["liaisons"]


@pytest.mark.parametrize("nodes, written", [(2, False), (3, True), (None, True)])
def test_a_tie_row_left_out_at_both_ends_of_a_line_of_two_nodes_is_not_written(shells, nodes, written):
    """A joint of the box meshed as one segment has both its nodes at corners where ties are written: a row
    left out at both corners holds no node, and is not written; with a node inside, or without the mesh, it is."""
    project = Ifc2CA(ifc_file=shells.box(*shells.BOX_VARIANTS["ff"]))
    data = project.parse_model(project.get_models()[0])
    constructor = CommandFileConstructor(data)
    tie_points = constructor.prepare()
    edges = [c for c in data["connections"] if c["geometry_type"] == "Edge"]
    mesh = None if nodes is None else _Mesh(data, nodes)
    constructor._mark_empty_edge_rows(edges, mesh, tie_points, model_tolerance(data))
    both_ends = [(rows, i) for rows in _edge_rows(data) for i, sans in enumerate(rows["sans"]) if len(sans) == 2]
    assert both_ends, "the precondition: some rows are left out at both ends of their joint"
    assert all(rows["empty"][i] is not written for rows, i in both_ends)
    others = [(rows, i) for rows in _edge_rows(data) for i, sans in enumerate(rows["sans"]) if len(sans) < 2]
    assert others and not any(rows["empty"][i] for rows, i in others)


@pytest.mark.parametrize("level, post, flat", [(0.0, None, True), (3.0, None, True), (3.0, 2.0e-6, False)])
def test_points_are_written_in_the_plane_only_for_a_model_at_one_z(shells, level, post, flat):
    """Code_Aster takes a mesh as plane, and its points as (x, y), only if every node is at one z, exactly: a plate
    with a support a hair under it is three-dimensional to it. The Code_Aster tests read the mesh's own nodes."""
    project = Ifc2CA(ifc_file=shells.plate(post=post, level=level))
    assert is_flat(project.parse_model(project.get_models()[0])) is flat
