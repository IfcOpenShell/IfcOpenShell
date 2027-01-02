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

"""How a load-transfer panel shares its load among its bearing edges: by hand on a rectangle, and against the rule
written out for one point at a time, on shapes with edges that end short, overhang, slant or stand inside."""

import math

import numpy as np
import pytest

from ifc2ca.bearing_edges import BearingEdges

PANEL = [(0, 0), (4, 0), (4, 2), (0, 2)]
SOUTH, EAST, NORTH, WEST = zip(PANEL, PANEL[1:] + PANEL[:1])
CORNERED = [(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]
TALL = [(0, 0), (8, 0), (8, 5), (5, 5), (5, 10), (0, 10)]
TRIANGLE = [(0, 0), (5, 0), (1, 3)]
TRAPEZIUM = [(0, 0), (4, 0), (4, 3), (0, 1)]
EAVES = [(-0.3, -0.5), (4, -0.5), (4.2, 2.7), (0, 2.5)]


def _sides(corners):
    return list(zip(corners, corners[1:] + corners[:1]))


# The corners of each panel, its bearing edges, and the height of each edge's line where they are on two parallel ones.
SHAPES = {
    "four sides": (PANEL, [SOUTH, EAST, NORTH, WEST], None),
    "three sides": (PANEL, [SOUTH, EAST, WEST], None),
    "two sides that meet": (PANEL, [SOUTH, EAST], None),
    "one way": (PANEL, [SOUTH, NORTH], [0, 2]),
    "one way, one side borne in part": (PANEL, [SOUTH, ((1, 2), (0, 2))], [0, 2]),
    "one way, over a gap": (PANEL, [((0, 0), (1, 0)), ((2, 0), (4, 0)), NORTH], [0, 0, 2]),
    "one way, gaps and eaves": (EAVES, [((0, 0), (1, 0)), ((2, 0), (4, 0)), ((3, 2), (1, 2))], [0, 0, 2]),
    "one way, edges past each other": (PANEL, [((0, 0), (1, 0)), ((4, 2), (3, 2))], [0, 2]),
    "balcony": (PANEL, [SOUTH], "one line"),
    "balcony on two parts of a side": (PANEL, [((0, 0), (1, 0)), ((3, 0), (4, 0))], "one line"),
    "on a line in its middle": (PANEL, [((0, 1), (4, 1))], "one line"),
    "beam under the middle": (PANEL, [SOUTH, NORTH, ((0.5, 1), (3.5, 1))], None),
    "beam across": (PANEL, [SOUTH, NORTH, ((2, 0), (2, 2))], None),
    "with an inner corner": (CORNERED, _sides(CORNERED), None),
    "with an inner corner and a beam": (TALL, [*_sides(TALL)[:1], *_sides(TALL)[2:], ((1, 1), (5, 1))], None),
    "triangle": (TRIANGLE, _sides(TRIANGLE), None),
    "trapezium": (TRAPEZIUM, _sides(TRAPEZIUM), None),
    "trapezium on its slope and its base": (TRAPEZIUM, _sides(TRAPEZIUM)[::2], None),
}


def _foot(p, edge):
    """The nearest point of an edge to a point, and how far along the edge it is."""
    a, b = np.array(edge, dtype=float)
    length = float(np.linalg.norm(b - a))
    along = min(max(float((p - a) @ (b - a)) / length, 0.0), length)
    return a + along * (b - a) / length, along


def _met(foot, p, edge):
    """Where the line from a point's foot through the point meets an edge: the distance from the foot over the point's,
    and how far along the edge; None where it misses it."""
    a, b = np.array(edge, dtype=float)
    v, e = p - foot, b - a
    across = v[1] * e[0] - v[0] * e[1]
    if abs(across) < 1e-12:
        return None
    s = ((a - foot)[1] * e[0] - (a - foot)[0] * e[1]) / across
    t = (v[0] * (a - foot)[1] - v[1] * (a - foot)[0]) / across
    return (s, t * float(np.linalg.norm(e))) if s > 1e-9 and 0.0 <= t <= 1.0 else None


def _plain(p, edges, lines):
    """The shares of a load of one at a point, as the rule reads: (edge, how far along it, share, offset)."""
    feet = [_foot(p, edge) for edge in edges]
    distances = [float(np.linalg.norm(p - foot)) for foot, _ in feet]
    nearest = min(range(len(edges)), key=distances.__getitem__)
    # An end that two edges share is the nearest point of both.
    own = [k for k, (foot, _) in enumerate(feet) if np.linalg.norm(foot - feet[nearest][0]) < 1e-9]
    foot = feet[nearest][0]
    if lines == "one line":
        return [(k, feet[k][1], 1.0 / len(own), (p - foot) / len(own)) for k in own]
    far, others, none = 0.0, [], np.zeros(2)
    hits = [(hit, k) for k in range(len(edges)) if k not in own for hit in [_met(foot, p, edges[k])] if hit]
    if hits:
        (distance, along), k = min(hits)
        far, others = 1.0 / distance, [(k, along)]
    elif lines:
        k = min((k for k in range(len(edges)) if lines[k] != lines[nearest]), key=distances.__getitem__)
        far, others = (p[1] - lines[nearest]) / (lines[k] - lines[nearest]), [(k, feet[k][1])]
    return [(k, feet[k][1], (1.0 - far) / len(own), none) for k in own] + [(k, at, far, none) for k, at in others]


def _inside(p, corners):
    inside = False
    for (x0, y0), (x1, y1) in _sides(corners):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < x0 + (p[1] - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _places(corners, count):
    """The points inside a panel of a grid of count by count over its box, and the area of each."""
    low, high = np.min(corners, axis=0), np.max(corners, axis=0)
    step = (high - low) / count
    grid = [low + step * (np.array(k) + 0.5) for k in np.ndindex(count, count)]
    return [p for p in grid if _inside(p, corners)], float(step[0] * step[1])


def _sums(edge_count, parts):
    """For each edge, its share, the moment of it along the edge, and the offsets."""
    sums = np.zeros((edge_count, 4))
    for edge, along, share, offset in parts:
        sums[edge] += [share, share * along, *offset]
    return sums


def _parts(shares):
    """What area_shares gives each edge, as parts at points: a quadratic along a stretch times the place along it is
    summed exactly at its start, middle and end (Simpson's rule)."""
    for edge, share in enumerate(shares):
        for start, end, values in share["stretches"]:
            for place, weight, value in zip((start, (start + end) / 2, end), (1, 4, 1), values):
                value = value * weight * (end - start) / 6
                yield edge, place, value[0], value[1:]
        for place, value in share["points"]:
            yield edge, place, value[0], value[1:]


def test_a_rectangle_on_four_sides_gives_trapezia_and_triangles():
    south, east, north, west = BearingEdges([SOUTH, EAST, NORTH, WEST], PANEL).area_shares()
    for long_side in (south, north):
        found = [(start, end, *values[:, 0]) for start, end, values in long_side["stretches"]]
        assert found == [pytest.approx(s) for s in [(0, 1, 0, 0.5, 1), (1, 3, 1, 1, 1), (3, 4, 1, 0.5, 0)]]
    for short_side in (east, west):
        found = [(start, end, *values[:, 0]) for start, end, values in short_side["stretches"]]
        assert found == [pytest.approx(s) for s in [(0, 1, 0, 0.5, 1), (1, 2, 1, 0.5, 0)]]
    assert not any(share["points"] for share in (south, east, north, west))


def test_a_rectangle_on_two_sides_or_one_gives_an_even_width():
    (start, end, values), *more = BearingEdges([SOUTH, NORTH], PANEL).area_shares()[0]["stretches"]
    assert (start, end, *values[:, 0]) == pytest.approx((0, 4, 1, 1, 1)) and not more
    # A balcony takes the whole depth, 2, and the moment of it about the edge, 2^2 / 2 for each length, as an offset.
    (start, end, values), *more = BearingEdges([SOUTH], PANEL).area_shares()[0]["stretches"]
    assert (start, end) == pytest.approx((0, 4)) and not more
    assert values == pytest.approx(np.array([[2.0, 0.0, 2.0]] * 3), abs=1e-9)


@pytest.mark.parametrize("name", SHAPES)
def test_a_load_at_a_point_is_shared_as_the_rule_reads(name):
    corners, edges, lines = SHAPES[name]
    bearing = BearingEdges(edges, corners)
    places, _ = _places(corners, 17)
    for p in places:
        found = _sums(
            len(edges), bearing.point_shares(p) and [(k, at, v[0], v[1:]) for k, at, v in bearing.point_shares(p)]
        )
        # A point as near to two edges takes the mean of what the rule gives on either side of it.
        beside = [
            _sums(len(edges), _plain(p + d, edges, lines))
            for d in np.array([(1, 0.3), (-1, -0.3), (0.3, -1), (-0.3, 1)]) * 1e-7
        ]
        if np.ptp(beside, axis=0).max() < 1e-5:
            assert found == pytest.approx(beside[0], abs=1e-5), p


@pytest.mark.parametrize("name", SHAPES)
def test_an_even_load_is_shared_as_its_points_are(name):
    """The widths an even load gives against the rule summed over a grid of points, which cuts the panel in steps where
    the nearest edge changes: they agree within those steps. The whole area is shared, to a billionth."""
    corners, edges, lines = SHAPES[name]
    bearing = BearingEdges(edges, corners)
    shares = _sums(len(edges), _parts(bearing.area_shares()))
    places, area = _places(corners, 43)
    summed = _sums(len(edges), [part for p in places for part in _plain(p, edges, lines)]) * area
    whole = 0.5 * sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in _sides(corners))
    assert shares[:, 0].sum() == pytest.approx(whole, rel=1e-8)
    assert np.abs(shares - summed).max() < 0.02 * whole * bearing.size


OPENING = [(0.6, 0.4), (1.4, 0.5), (1.2, 1.1), (0.5, 0.9)]


@pytest.mark.parametrize("name", SHAPES)
def test_the_load_over_an_opening_is_shared_as_its_points_are(name):
    corners, edges, lines = SHAPES[name]
    shares = _sums(len(edges), _parts(BearingEdges(edges, corners, OPENING).area_shares()))
    places, area = _places(OPENING, 43)
    summed = _sums(len(edges), [part for p in places for part in _plain(p, edges, lines)]) * area
    whole = 0.5 * sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in _sides(OPENING))
    assert shares[:, 0].sum() == pytest.approx(whole, rel=1e-8)
    assert np.abs(shares - summed).max() < 0.02 * whole * np.linalg.norm(np.ptp(corners, axis=0))


@pytest.mark.parametrize("name", ["four sides", "one way", "one way, edges past each other", "triangle", "trapezium"])
def test_shares_in_line_with_the_load_keep_its_moment(name):
    """Where every part of the load has an edge opposite, the shares act where the load did, as a whole."""
    corners, edges, _ = SHAPES[name]
    moment = np.zeros(2)
    for edge, along, share, _ in _parts(BearingEdges(edges, corners).area_shares()):
        a, b = np.array(edges[edge], dtype=float)
        moment += share * (a + along * (b - a) / np.linalg.norm(b - a))
    x, y = zip(*corners, corners[0])
    twice = [x[k] * y[k + 1] - x[k + 1] * y[k] for k in range(len(corners))]
    expected = [sum((c[k] + c[k + 1]) * t for k, t in enumerate(twice)) / 6 for c in (x, y)]
    assert moment == pytest.approx(expected, rel=1e-7)


SHORT_NORTH = [SOUTH, ((0, 2), (1, 2))]


@pytest.mark.parametrize(
    "corners, edges, point, expected",
    [
        # Nearest to the end of the short edge: along the line from that end through the load.
        (PANEL, SHORT_NORTH, (1.2, 1.5), {0: (0.25, 1.8), 1: (0.75, 1.0)}),
        # That line misses the long edge, or the long edge is the nearer: by the lever rule, at the nearest points.
        (PANEL, SHORT_NORTH, (1.5, 1.95), {0: (0.025, 1.5), 1: (0.975, 1.0)}),
        (PANEL, SHORT_NORTH, (1.2, 0.5), {0: (0.75, 1.2), 1: (0.25, 1.0)}),
        # Past a line, the far one is lifted.
        ([(0, -1), (4, -1), (4, 3), (0, 3)], [SOUTH, NORTH], (1, 2.5), {0: (-0.25, 1.0), 1: (1.25, 3.0)}),
        # Where the line through the load meets a slope, and not the slope's own nearest point to it.
        (TRAPEZIUM, _sides(TRAPEZIUM), (2, 0.5), {0: (0.75, 2.0), 2: (0.25, math.sqrt(5))}),
        # A beam under the middle bears before the far side does.
        (PANEL, [SOUTH, NORTH, ((0, 1), (4, 1)), WEST], (2, 0.25), {0: (0.75, 2.0), 2: (0.25, 2.0)}),
        # Two edges that the line meets where they join.
        (
            PANEL,
            [SOUTH, ((0, 2), (2, 2)), ((2, 2), (4, 2)), EAST],
            (2, 0.5),
            {0: (0.75, 2), 1: (0.125, 2), 2: (0.125, 0)},
        ),
        # On an edge, all of it there.
        (PANEL, [SOUTH, NORTH], (1, 0), {0: (1.0, 1.0)}),
    ],
)
def test_the_shares_of_single_loads_agreed_on(corners, edges, point, expected):
    """By hand, and as ifc_structural_mechanics shares them, the other reader of this convention."""
    found = {edge: (share[0], at) for edge, at, share in BearingEdges(edges, corners).point_shares(point)}
    assert found.keys() == expected.keys()
    for edge, values in expected.items():
        assert found[edge] == pytest.approx(values, abs=1e-9)


def test_lines_a_little_out_of_parallel_are_two_parallel_lines():
    """Edges drawn with a millimetre of slip span one way as true ones do, eaves and all."""
    slipped = [((0, 0.001), (4, 0)), ((4, 2), (0, 2.001))]
    bearing = BearingEdges(slipped, [(0, -0.5), (4, -0.5), (4, 2), (0, 2)])
    assert bearing.lines is not None
    (south, _, over), (north, _, lifted) = bearing.point_shares((1, -0.5))
    assert (south, north) == (0, 1)
    assert over[0] == pytest.approx(1.25, abs=1e-3) and lifted[0] == pytest.approx(-0.25, abs=1e-3)


def test_edges_in_a_row_that_slip_are_on_one_line():
    """Two walls in a row, four centimetres out of line as where one is thicker, take a balcony's load with its moment:
    as two parallel lines, four centimetres apart, they would take many times the load."""
    bearing = BearingEdges([((0, 0), (1.5, 0)), ((2, 0.04), (4, 0.04))], PANEL)
    assert bearing.one_line
    assert all(0.0 <= share <= 4.0 * 2.0 for _, _, share, _ in _parts(bearing.area_shares()))


@pytest.mark.parametrize("name", ["with an inner corner and a beam", "one way, gaps and eaves"])
def test_a_panel_turned_shares_as_before(name):
    """Edges at right angles and parallel, which rounding sets a hair off when the panel is turned."""
    corners, edges, _ = SHAPES[name]
    expected = _sums(len(edges), _parts(BearingEdges(edges, corners).area_shares()))[:, :2]
    for angle in np.linspace(0.1, 6.2, 12):
        turn = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
        turned = BearingEdges(np.array(edges, dtype=float) @ turn.T, np.array(corners, dtype=float) @ turn.T)
        assert _sums(len(edges), _parts(turned.area_shares()))[:, :2] == pytest.approx(expected, abs=1e-5), angle


def test_edges_drawn_to_a_millimetre_share_as_true_ones():
    """Each end a millimetre or two from its corner, and the widths along each edge as it was drawn: what each edge takes
    is what the true one takes, and no width lies past the edge's own length."""
    slip = np.array([(1, -1), (-1, 1), (2, 1), (-1, -2), (1, 2), (-2, -1), (1, 1), (-1, 1)]).reshape(4, 2, 2) / 1000
    edges = np.array([SOUTH, EAST, NORTH, WEST], dtype=float) + slip
    shares = BearingEdges(edges, PANEL).area_shares()
    true = BearingEdges([SOUTH, EAST, NORTH, WEST], PANEL).area_shares()
    assert _sums(4, _parts(shares)) == pytest.approx(_sums(4, _parts(true)), abs=5e-3)
    assert _sums(4, _parts(shares))[:, 0].sum() == pytest.approx(8.0, rel=1e-9)
    for (a, b), share in zip(edges, shares):
        assert share["stretches"][-1][1] == pytest.approx(np.linalg.norm(b - a), abs=1e-12)


def test_ends_that_differ_by_rounding_are_one():
    """An inner corner whose two edges end a rounding error apart, turned and moved far from the origin."""
    turn = np.array([[math.cos(0.3), -math.sin(0.3)], [math.sin(0.3), math.cos(0.3)]])
    corners = np.array(CORNERED, dtype=float) @ turn.T + [1234.5, -987.6]
    edges = [(a + 1e-11, b - 1e-11) for a, b in zip(corners, np.roll(corners, -1, axis=0))]
    moved = _sums(6, _parts(BearingEdges(edges, corners).area_shares()))
    assert moved == pytest.approx(_sums(6, _parts(BearingEdges(_sides(CORNERED), CORNERED).area_shares())), abs=1e-5)
