# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2027 Ioannis P. Christovasilis <ipc@aethereng.com>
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

"""The openings of surface members and surface connections: how they are read, and what the loads, the connections and
the load-transfer panels make of them. The same models are run in test_codeaster.py."""

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import coupling_split_points, off_members_report, partial_line_relations, relation_gaps
from ifc2ca.geometry import line_stretches_met, meets_whole_line, point_distance, polygon_area, rings

# A panel 4 by 3 with an opening 1 by 1, whose centre is off the panel's.
PANEL = [(0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0)]
OPENING = [(1, 0.5, 0), (2, 0.5, 0), (2, 1.5, 0), (1, 1.5, 0)]
LOAD = 1.0e3


def _data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _named(data):
    return {item["Name"]: item for item in data["members"] + data["panels"] + data["connections"]}


def _slab(shells, **options):
    b = shells.Builder("Slab with an opening")
    return b, b.panel("Slab", PANEL, (0, 0, 1), (1, 0, 0), 0.2, openings=[OPENING], **options)


@pytest.mark.parametrize("order", [(0, 1, 2), (1, 0, 2), (2, 1, 0)])
def test_the_outline_is_the_largest_bound_wherever_the_file_lists_it(shells, order):
    b = shells.Builder("Slab with two openings")
    far = [(x + 1.5, y + 1, z) for x, y, z in OPENING]
    slab = b.panel("Slab", PANEL, (0, 0, 1), (1, 0, 0), 0.2, openings=[OPENING, far])
    face = slab.Representation.Representations[0].Items[0]
    face.Bounds = [face.Bounds[k] for k in order]
    b.curve_connection("Edge", PANEL[0], PANEL[1], (0, 0, 1), "fixed", [(slab, "none")])
    (member,) = _data(b.finish())["members"]
    assert np.allclose(member["geometry"], PANEL)
    corners = {tuple(map(tuple, np.round(ring, 9))) for ring in member["openings"]}
    assert corners == {tuple(tuple(map(float, p)) for p in ring[::-1]) for ring in (OPENING, far)}


def test_a_bound_may_be_a_loop_of_points_or_a_single_one(shells):
    """An opening given as an IfcPolyLoop is read as one of edges is, and an IfcVertexLoop bounds no area."""
    b, slab = _slab(shells)
    b.curve_connection("Edge", PANEL[0], PANEL[1], (0, 0, 1), "fixed", [(slab, "none")])
    face = slab.Representation.Representations[0].Items[0]
    poly = b.f.create_entity("IfcPolyLoop", Polygon=[b.point(p) for p in OPENING])
    dot = b.f.create_entity("IfcVertexLoop", LoopVertex=b.vertex((3, 2, 0)))
    bounds = [b.f.create_entity("IfcFaceBound", Bound=loop, Orientation=True) for loop in (dot, poly)]
    face.Bounds = [*bounds, face.Bounds[0]]
    (member,) = _data(b.finish())["members"]
    assert np.allclose(member["geometry"], PANEL)
    assert np.allclose(member["openings"], [OPENING])


def test_openings_are_read_in_the_files_length_unit(shells):
    ifc_file = shells.restated(shells.slotted_strip())
    (member,) = _data(ifc_file)["members"]
    low, high = (shells.SLOT_W - shells.SLOT_OPEN) / 2, (shells.SLOT_W + shells.SLOT_OPEN) / 2
    expected = [(x, y, 0) for x, y in [(shells.SLOT_FROM, low), (shells.SLOT_TO, high)]]
    (opening,) = member["openings"]
    assert np.min(opening, axis=0) == pytest.approx(expected[0])
    assert np.max(opening, axis=0) == pytest.approx(expected[1])


@pytest.mark.parametrize("way", [1, -1])
def test_the_area_and_the_centroid_leave_the_openings_out(way):
    """At map coordinates and on a slope, with the opening's corners either way round."""
    turn = np.array([[1, 0, 0], [0, 0.8, 0.6], [0, -0.6, 0.8]])
    place = np.array([5e5, 4.6e6, 100.0])
    polygon = [np.array(ring, dtype=float) @ turn + place for ring in (PANEL, OPENING[::way])]
    area, normal, centroid = polygon_area(polygon)
    assert area == pytest.approx(11.0)
    assert normal == pytest.approx(np.array([0, 0, 1]) @ turn)
    expected = np.array([(12 * 2 - 1.5) / 11, (12 * 1.5 - 1.0) / 11, 0])
    assert centroid == pytest.approx(expected @ turn + place, abs=1e-8)


def test_loads_and_weight_act_on_what_the_openings_leave(shells):
    """The totals the load check holds Code_Aster to: the forces and their moments about the origin."""
    b, slab = _slab(shells)
    b.curve_connection("Edge", PANEL[0], PANEL[1], (0, 0, 1), "fixed", [(slab, "none")])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -LOAD))])
    b.load_case("LC2", [], self_weight=(0.0, 0.0, -1.0))
    first, second = (np.array(case["ifc_totals"]) for case in _data(b.finish())["load_cases"])
    x, y = (12 * 2 - 1.5) / 11, (12 * 1.5 - 1.0) / 11
    assert first == pytest.approx(-LOAD * 11 * np.array([0, 0, 1, y, -x, 0]))
    weight = shells.CONCRETE["rho"] * 9.81 * 0.2
    assert second == pytest.approx(first * weight / LOAD)


def test_nothing_is_joined_to_a_slab_inside_its_opening(shells):
    """A post whose head is in the opening, half a metre from its sides, is a gap of the model; one at the opening's
    corner is not."""
    b, slab = _slab(shells)
    b.point_connection("Middle", (1.5, 1.0, 0), "pinned", [(slab, "none")])
    b.point_connection("Corner", OPENING[2], "pinned", [(slab, "none")])
    data = _data(b.finish())
    gaps = {gap["connection_name"]: gap["distance"] for gap in relation_gaps(data)}
    assert gaps == {"Middle": pytest.approx(0.5)}
    assert point_distance((1.5, 1.0, 2.0), data["members"][0]) == pytest.approx(np.hypot(0.5, 2.0))


@pytest.mark.parametrize(
    "ends, met",
    [
        (((0, 1, 0), (4, 1, 0)), [(0, 1), (2, 4)]),  # across the opening
        (((1, 0, 0), (1, 3, 0)), [(0, 3)]),  # along its side
        (((1.2, 1, 0), (1.8, 1, 0)), []),  # inside it
        (((0, 2, 0), (4, 2, 0)), [(0, 4)]),  # beside it
    ],
)
def test_a_line_meets_a_slab_on_either_side_of_an_opening(ends, met):
    member = {"geometry_type": "Face", "geometry": PANEL, "openings": [OPENING]}
    line = {"geometry_type": "Edge", "geometry": ends}
    assert line_stretches_met(member, line, 1e-6) == [pytest.approx(stretch) for stretch in met]
    if met != [(0, 3)]:  # taken as met in part, as its ends are the opening's corners
        assert meets_whole_line(member, line, 1e-6) == (met == [(0, 4)])


def test_a_line_across_an_opening_is_split_at_its_sides(shells):
    """A rib along a slab and across its opening is tied to the slab where the slab is."""
    data = _data(shells.slotted_strip(rib=0.2))
    named = _named(data)
    axis = named["Axis"]["ref_id"]
    assert partial_line_relations(data) == {axis: [named["Slab"]["ref_id"]]}
    points = np.array(coupling_split_points(data)[axis])
    assert points[:, 0] == pytest.approx([shells.SLOT_FROM, shells.SLOT_TO])
    assert off_members_report(data) == []


def test_the_foot_of_a_door_is_no_part_of_a_wall(shells):
    """An opening drawn down to the outline, which shares a part of it: a line along the foot is off the wall there."""
    b = shells.Builder("Wall with a door")
    door = [(1, 0, 0), (2, 0, 0), (2, 2, 0), (1, 2, 0)]
    wall = b.panel("Wall", PANEL, (0, 0, 1), (1, 0, 0), 0.2, openings=[door])
    b.curve_connection("Foot", PANEL[0], PANEL[1], (0, 0, 1), "fixed", [(wall, "none")])
    b.curve_connection("Side", PANEL[1], PANEL[2], (0, 0, 1), "none", [(wall, "none")])
    (line,) = off_members_report(_data(b.finish()))
    assert "'Foot': its line from (1, 0, 0) m to (2, 0, 0) m lies on none of its members" in line


def test_a_line_support_is_named_where_it_crosses_an_opening_alone(shells):
    b, slab = _slab(shells)
    b.curve_connection("Line", (0, 1, 0), (4, 1, 0), (0, 0, 1), "pinned", [(slab, "none")])
    (line,) = off_members_report(_data(b.finish()))
    assert "'Line': its line from (1, 1, 0) m to (2, 1, 0) m lies on none of its members" in line


@pytest.mark.parametrize("openings", [[], [OPENING]])
@pytest.mark.parametrize("past", [0, 1])
def test_a_surface_support_may_run_under_an_opening_and_not_past_the_outline(shells, openings, past):
    """The ground under a raft is often drawn whole, and holds nothing in the raft's openings."""
    b, slab = _slab(shells)
    ground = [(x + past * (x > 0), y, z) for x, y, z in PANEL]
    b.surface_connection("Ground", ground, (0, 0, 1), (1, 0, 0), "pinned", [(slab, "none")], openings=openings)
    report = off_members_report(_data(b.finish()))
    assert len(report) == past
    assert all("'Ground': its point (4.5, " in line for line in report)


def _panel_between_beams(shells, sides, openings):
    b = shells.Builder("Panel with an opening")
    profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="P", XDim=0.2, YDim=0.2)
    panel = b.transfer_panel("Panel", PANEL, (0, 0, 1), (1, 0, 0), openings=openings)
    for side, k in zip("SENW", range(4)):
        if side in sides:
            start, end = PANEL[k], PANEL[(k + 1) % 4]
            beam = b.beam(f"Beam {side}", start, end, (0, 0, 1), profile)
            related = [(panel, "none"), (beam, "none")]
            b.curve_connection(f"Edge {side}", start, end, (0, 0, 1), "none", related)
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -LOAD))])
    return _named(_data(b.finish()))


def _width(conn, x):
    """The load per length a connection takes at x along it, over the load."""
    found = 0.0
    for load in conn["line_loads"]:
        for start, end, *values in load["stretches"]:
            if start < x < end:
                t = (x - start) / (end - start)
                shape = [(1 - t) * (1 - 2 * t), 4 * t * (1 - t), t * (2 * t - 1)]
                found += float(np.dot(shape, values)) * load["loads"]["FZ"][0] / -LOAD
    return found


def test_a_panel_spans_around_its_opening(shells):
    """Between two beams, each part of the load goes to them by the lever rule: beside the opening each takes half the
    span, 1.5, and across it less the opening's part, 1 wide with its middle a third of the span from the beam S."""
    named = _panel_between_beams(shells, "SN", [OPENING])
    for name, place in (("Edge S", lambda x: x), ("Edge N", lambda x: 4 - x)):
        less = 2 / 3 if name == "Edge S" else 1 / 3
        for x, expected in ((0.5, 1.5), (1.5, 1.5 - less), (3.0, 1.5)):
            assert _width(named[name], place(x)) == pytest.approx(expected)


@pytest.mark.parametrize("sides", ["SENW", "SEW", "SE", "S"])
def test_the_edges_of_a_panel_take_its_load_without_its_opening(shells, sides):
    whole, pierced = (_panel_between_beams(shells, sides, openings) for openings in ([], [OPENING]))

    def total(named):
        parts = [
            (end - start) * np.dot(values, [1, 4, 1]) / 6 * load["loads"]["FZ"][0]
            for side in sides
            for load in named[f"Edge {side}"]["line_loads"]
            if "FZ" in load["loads"]
            for start, end, *values in load["stretches"]
        ]
        points = [
            value * load["loads"]["FZ"][0]
            for side in sides
            for load in named[f"Edge {side}"]["line_loads"]
            if "FZ" in load["loads"]
            for _, value in load["points"]
        ]
        return sum(parts) + sum(points)

    assert total(whole) == pytest.approx(-12 * LOAD)
    assert total(pierced) == pytest.approx(-11 * LOAD)


def test_an_item_read_before_openings_were_has_none():
    """A JSON file written by an earlier ifc2ca has no "openings"."""
    (outline,) = rings({"geometry": PANEL, "geometry_type": "Face"})
    assert np.allclose(outline, PANEL)
