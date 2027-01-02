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

"""How a load-transfer panel shares its load among its bearing edges, in the panel's own plane.

The rule is the one agreed for IFC on https://github.com/IfcOpenShell/analysis-models/issues/9. The load at a point is
shared by the lever rule between the nearest point of the nearest bearing edge and the bearing edge opposite, the next
one that the line from there through the load meets: both shares are in line with the load, so its force and its moment
are kept. Where no edge is opposite, the nearest takes all of it, and the moment of moving it there is lost. Two cases
differ:

- Every bearing edge on one line, as at a balcony: the nearest edge takes the load with its moment.
- The bearing edges on two parallel lines: the panel spans from line to line, so where the line through the load meets
  no edge, each line still takes its share by the lever rule, at the nearest point of its edges. Where the panel hangs
  over a line, as at eaves, that line takes more than the load there and the other is lifted.

An even load is integrated along families of rays, in closed form on each ray: at right angles to an edge for the loads
nearest to its inside, and around an end for those nearest to it. Along a family the shares change their form where one
limit of the rays takes over from another, and every limit is a quadratic, or its like around a point, so those places
are found from equations. What an edge takes is a width: the area of panel each length of it carries, a quadratic along
each stretch of the edge. On a rectangle these are the usual trapezia and triangles."""

from __future__ import annotations

import numpy as np

# An edge is where the file draws it to this share of the panel's size, a millimetre or a few: an end as near to a corner
# of the panel, or to the end of another edge, is there.
DRAWN = 1e-3
# Edges within a degree of parallel are parallel, and edges nearer to one line than this share of the panel's size are
# on it, such as walls of different thickness in a row: a lever arm as short would give forces many times the load.
PARALLEL = 0.0175
ONE_LINE = 1e-2

# In the panel's own size, which every length here is taken in: a distance that is none, one past every place of the
# panel, the error of a width that is followed by a quadratic, and the error of an area.
_NONE = 1e-9
_FAR = 9.0
_WIDTH_ERROR = 1e-4
_AREA_ERROR = 1e-10

_NODES, _WEIGHTS = np.polynomial.legendre.leggauss(8)
# The Legendre polynomials up to the quadratic at the start, the middle and the end of a stretch.
_AT_ENDS = np.polynomial.legendre.legvander(np.array([-1.0, 0.0, 1.0]), 2)


class BearingEdges:
    """The bearing edges of a panel, each given by its two ends in the panel's plane. No two overlap along a line, and
    each is longer than DRAWN times the panel's size, twice over at least.

    Every share is given as three values: the area of panel an edge takes, and the x and y of the sum of each part's
    area times its offset from the edge, which gives the moment the edge takes. They are zero but on one line."""

    def __init__(self, ends, corners, opening=None):
        """ends: the two ends of each edge. corners: the panel's outline, counter-clockwise. opening: the corners of an
        opening in the panel, counter-clockwise too, to share the load there would be over it alone (area_shares)."""
        ends, corners = np.asarray(ends, dtype=float), np.asarray(corners, dtype=float)
        self.origin = corners.mean(axis=0)
        self.size = float(np.linalg.norm(np.ptp(np.vstack([corners, ends.reshape(-1, 2)]), axis=0)))
        self.corners = (corners - self.origin) / self.size
        # An end drawn a hair from a corner or from the end of another edge is there.
        points = list(self.corners)
        for end in ((ends - self.origin) / self.size).reshape(-1, 2):
            apart, point = min(((np.linalg.norm(p - end), k, p) for k, p in enumerate(points)), key=lambda x: x[:2])[
                ::2
            ]
            points.append(point if apart <= DRAWN else end)
        self._set(np.array(points[len(corners) :]).reshape(-1, 2, 2))
        self.given = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
        self.lines = self._two_lines() if len(ends) > 1 else None
        self.one_line = len(ends) == 1 or self.lines is not None and self.lines["span"] is None
        if self.one_line:
            self.lines = None
        if opening is not None:
            self.corners = (np.asarray(opening, dtype=float) - self.origin) / self.size

    def _set(self, ends):
        self.ends = ends
        self.length = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
        self.along = (ends[:, 1] - ends[:, 0]) / self.length[:, None]
        self.normal = _turned(self.along)

    def _two_lines(self) -> dict | None:
        """The line or the two parallel lines every edge lies on, or None: "x" and "y", the axes along them and from
        the first to the second, "y0", where the first is, "span", their distance (None for one line), "on", the line
        each edge is on, and "between", the place of each edge's ends along x. The edges are moved onto their line, so
        that lines a little out of parallel are taken as parallel."""
        x = self.along[0]
        y = _turned(x)
        if (np.abs(self.along @ y) > PARALLEL).any():
            return None
        offsets = self.ends.mean(axis=1) @ y
        first = np.abs(offsets - offsets[0]) <= ONE_LINE
        if first.all():
            return {"span": None}
        second = offsets[~first]
        if (np.abs(second - second[0]) > ONE_LINE).any():
            return None
        y0, y1 = offsets[first].mean(), second.mean()
        if y1 < y0:
            x, y, y0, y1 = -x, -y, -y0, -y1
        between = self.ends @ x
        self._set(between[..., None] * x + np.where(first, y0, y1)[:, None, None] * y)
        return {"x": x, "y": y, "y0": y0, "span": y1 - y0, "on": np.where(first, 0, 1), "between": between}

    # The rule along rays. A ray starts at a point of an edge, the nearest one to every load up to some distance along
    # it. o and v are the starts and the directions of n rays, and `own` the edges each starts from.

    def _others(self, own):
        return np.array([edge for edge in range(len(self.ends)) if edge not in own], dtype=int)

    def _reach(self, o, v, own):
        """How far along each ray its start stays the nearest point of an edge to it, and which point or line of the
        others ends that: the circle through the start, centred on the ray, that first touches another edge."""
        others = self._others(own)
        if not len(others):
            return np.full(len(o), _FAR), np.zeros(len(o), dtype=int)
        offsets = self.ends[others].reshape(1, -1, 2) - o[:, None]
        toward = (offsets * v[:, None]).sum(axis=-1)
        with np.errstate(divide="ignore", invalid="ignore"):
            ends = np.where(toward > 0.0, (offsets**2).sum(axis=-1) / (2.0 * toward), np.inf)
            height = ((self.ends[others, 0] - o[:, None]) * self.normal[others]).sum(axis=-1)
            side = np.where(height < 0.0, -1.0, 1.0)
            # None for a ray that leads straight away from the line.
            toward = 1.0 + (v @ self.normal[others].T) * side
            lines = np.where(toward > _NONE, height * side / toward, np.inf)
            centres = o[:, None] + lines[..., None] * v[:, None]
            at = ((centres - self.ends[others, 0]) * self.along[others]).sum(axis=-1)
            lines = np.where((at >= 0.0) & (at <= self.length[others]), lines, np.inf)
        every = np.minimum(np.hstack([ends, lines]), _FAR)
        which = _first_least(every)
        return every[np.arange(len(o)), which], which

    def _opposite(self, o, v, own):
        """The edge each ray meets first beyond its start: the distance (infinite where it meets none), the edge (-1)
        and the place along it."""
        others = self._others(own)
        if self.one_line or not len(others):
            return np.full(len(o), np.inf), np.full(len(o), -1), np.zeros(len(o))
        across = v @ self.normal[others].T
        height = ((self.ends[others, 0] - o[:, None]) * self.normal[others]).sum(axis=-1)
        with np.errstate(divide="ignore", invalid="ignore"):
            distance = height / across
            met = o[:, None] + distance[..., None] * v[:, None]
            at = ((met - self.ends[others, 0]) * self.along[others]).sum(axis=-1)
            ok = (np.abs(across) > _NONE) & (distance > _NONE) & (at >= -_NONE) & (at <= self.length[others] + _NONE)
        distance = np.where(ok, distance, np.inf)
        which = _first_least(distance)
        rays = np.arange(len(o))
        found = np.isfinite(distance[rays, which])
        return distance[rays, which], np.where(found, others[which], -1), np.where(found, at[rays, which], 0.0)

    def _rays(self, o, v, power, feet):
        """The shares of the loads along rays from their starts, as a family gives them (_families): a load nearer to
        another edge is left out. power: 1 where the rays are parallel, 2 where they spread from a point. feet: (edge,
        place along it) of the start, shared equally by the edges that end there. On two lines only the rays that meet
        an edge opposite count: _across takes the others."""
        own = [edge for edge, _ in feet]
        limit, nearest = self._reach(o, v, own)
        area, moment, state = _inside(self.corners, o, v, np.zeros(len(o)), limit, power)
        distance, opposite, at = self._opposite(o, v, own)
        far = moment / distance
        near = area - far
        if self.lines is not None:
            near = np.where(opposite < 0, 0.0, near)
        offset = moment[:, None] * v if self.one_line else np.zeros_like(v)
        taken = [(np.full(len(o), edge), place, np.column_stack([near, offset]) / len(feet)) for edge, place in feet]
        taken.append((opposite, at, _areas(far)))
        # What ends the reach of an edge matters where the panel goes on past it.
        nearest = np.where((np.abs(state) == 3).any(axis=1), nearest, -1)
        return np.column_stack([nearest, opposite, state]), taken

    def _beside(self, edge, side):
        """The family of the loads nearest to the inside of an edge, on one side of it, by the place along it; and the
        places where its shares may change."""
        start, v = self.ends[edge, 0], side * self.normal[edge]

        def family(u):
            o = start + u[:, None] * self.along[edge]
            return self._rays(o, np.broadcast_to(v, o.shape), 1, [(edge, u)])

        # The limits of the rays as quadratics of the place u, by their coefficients from the constant on: the reach up
        # to a point and up to a line, on either side of it, and the crossings of the panel's sides and of the edges.
        others = self._others([edge])
        points = self.ends[others].reshape(-1, 2) - start
        height, at = points @ v, points @ self.along[edge]
        ahead = np.abs(height) > _NONE
        height, at = height[ahead], at[ahead]
        limits = [np.column_stack([(height**2 + at**2) / (2 * height), -at / height, 1 / (2 * height)])]
        for through, normal, spread in self._lines_met(others):
            slope = spread + normal @ v
            met = np.abs(slope) > _NONE
            away = ((through - start) * normal).sum(axis=1)
            limits.append(
                np.column_stack([away, -normal @ self.along[edge], np.zeros(len(away))])[met] / slope[met, None]
            )
        cuts = np.vstack([self.corners, self.ends.reshape(-1, 2)]) - start
        return family, 0.0, self.length[edge], np.concatenate([cuts @ self.along[edge], _crossings(np.vstack(limits))])

    def _around(self, point, feet):
        """The family of the loads nearest to an end of edges, by the angle around it; and the angles where its shares
        may change."""

        def family(u):
            places = [(edge, np.full(len(u), place)) for edge, place in feet]
            v = np.column_stack([np.cos(u), np.sin(u)])
            return self._rays(np.broadcast_to(point, v.shape), v, 2, places)

        # The limits of the rays, each a / (b + v . p) for the direction v of the ray, as [a, b, p]. Two are equal where
        # v . (a1 p2 - a2 p1) = a2 b1 - a1 b2.
        others = self._others([edge for edge, _ in feet])
        points = self.ends[others].reshape(-1, 2) - point
        limits = [np.column_stack([(points**2).sum(axis=1) / 2, np.zeros(len(points)), points])]
        for through, normal, spread in self._lines_met(others):
            away = ((through - point) * normal).sum(axis=1)
            limits.append(np.column_stack([away, np.full(len(away), spread), normal]))
        limits = np.vstack(limits)
        one, two = (limits[k] for k in np.triu_indices(len(limits), 1))
        p = one[:, :1] * two[:, 2:] - two[:, :1] * one[:, 2:]
        size = np.linalg.norm(p, axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            turn = np.arccos((two[:, 0] * one[:, 1] - one[:, 0] * two[:, 1]) / size)
        angles = np.arctan2(p[:, 1], p[:, 0])
        cuts = np.vstack([self.corners, self.ends.reshape(-1, 2)]) - point
        cuts = cuts[np.linalg.norm(cuts, axis=1) > _NONE]
        angles = np.concatenate([np.arctan2(cuts[:, 1], cuts[:, 0]), angles + turn, angles - turn])
        first, last = self._beyond(point, feet)
        return family, first, last, first + (angles - first) % (2.0 * np.pi)

    def _lines_met(self, others):
        """The lines that limit a ray as (points on them, normals, 1 or 0): those of the other edges, whose reach ends
        where the distance to the line equals the distance along the ray, on either side (1), and those of the other
        edges and of the panel's sides, where the ray crosses them (0)."""
        sides = np.roll(self.corners, -1, axis=0) - self.corners
        normals = _turned(sides / np.linalg.norm(sides, axis=1)[:, None])
        through, normal = self.ends[others, 0], self.normal[others]
        return [(through, normal, 1.0), (through, -normal, 1.0), (through, normal, 0.0), (self.corners, normals, 0.0)]

    # The two parallel lines, by the place x along them and the height y from the first to the second.

    def _nearest_on(self, line, x):
        """The edge of a line nearest to each place along it, the nearest place on the edge, and how far along it."""
        edges = np.flatnonzero(self.lines["on"] == line)
        between = self.lines["between"][edges]
        places = np.clip(np.asarray(x)[:, None], between.min(axis=1), between.max(axis=1))
        which = np.abs(places - np.asarray(x)[:, None]).argmin(axis=1)
        edge, place = edges[which], places[np.arange(len(which)), which]
        return edge, place, np.abs(place - self.lines["between"][edge, 0])

    def _across(self, x):
        """The family of the loads between two lines that each line takes its share of at the nearest point of its
        edges, by the place along the lines: every load but those whose line to the edge opposite meets it (_rays)."""
        lines, span = self.lines, self.lines["span"]
        o = x[:, None] * lines["x"] + lines["y0"] * lines["y"]
        v = np.broadcast_to(lines["y"], o.shape)
        edges, places, at = zip(self._nearest_on(0, x), self._nearest_on(1, x))
        area, moment, state = _inside(self.corners, o, v, np.full(len(x), -_FAR), np.full(len(x), _FAR), 1)
        labels = [*edges, *(np.sign(x - place) for place in places), state]
        for line in (0, 1):
            beyond = np.abs(x - places[line])
            # The height from this line up to which it is the nearer one.
            nearer = (span**2 + (x - places[1 - line]) ** 2 - beyond**2) / (2.0 * span)
            for low, high in self._meeting(line, x, places[line]):
                high = np.maximum(np.minimum(high, nearer), low)
                limits = (low, high) if line == 0 else (span - high, span - low)
                met = _inside(self.corners, o, v, *limits, 1)
                area, moment = area - met[0], moment - met[1]
                labels += [met[2], high > low, high == nearer]
        far = moment / span
        return np.column_stack(labels), [(edges[0], at[0], _areas(area - far)), (edges[1], at[1], _areas(far))]

    def _meeting(self, line, x, place):
        """For each edge of the other line, the heights from this line between which the line through the load, from the
        end of this line's nearest edge that lies at `place`, meets it: none for x beside an edge of this line."""
        beyond = np.abs(x - place)
        side = np.where(x < place, -1.0, 1.0)
        for edge in np.flatnonzero(self.lines["on"] != line):
            reach = np.sort(side[:, None] * (self.lines["between"][edge] - place[:, None]), axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                low = np.where(reach[:, 1] > 0.0, beyond * self.lines["span"] / reach[:, 1], np.inf)
                high = np.where(reach[:, 0] > 0.0, beyond * self.lines["span"] / reach[:, 0], np.inf)
            none = beyond <= _NONE
            yield np.where(none, 0.0, np.minimum(low, _FAR)), np.where(none, 0.0, np.minimum(high, _FAR))

    def _across_pieces(self):
        """The stretches along the two lines where the nearest points keep their kind, each (start, end, the places
        where the shares may change)."""
        lines, span = self.lines, self.lines["span"]
        on = [np.sort(lines["between"][lines["on"] == line], axis=None) for line in (0, 1)]
        corners = self.corners @ lines["x"]
        sides = np.column_stack([self.corners, np.roll(self.corners, -1, axis=0)]).reshape(-1, 2, 2)
        x, y = sides @ lines["x"], sides @ lines["y"] - lines["y0"]
        cuts = np.unique(np.concatenate([corners, *on, *((ends[1:] + ends[:-1]) / 2 for ends in on)]))
        cuts = cuts[(cuts >= corners.min()) & (cuts <= corners.max())]
        for start, end in zip(cuts, cuts[1:]):
            middle = np.array([(start + end) / 2])
            # The limits as quadratics of x, by their coefficients: the panel's sides here, and for the line whose
            # nearest point is an end at e, the height where the other line gets nearer and the lines to its ends.
            here = (x.min(axis=1) < middle) & (x.max(axis=1) > middle)
            slope = (y[here, 1] - y[here, 0]) / (x[here, 1] - x[here, 0])
            limits = [np.column_stack([y[here, 0] - slope * x[here, 0], slope, np.zeros(len(slope))])]
            places = [self._nearest_on(line, middle)[1][0] for line in (0, 1)]
            for line in (0, 1):
                e, other = places[line], places[1 - line]
                if e == middle[0]:
                    continue
                if other == middle[0]:
                    heights = [(span**2 - e**2, 2 * e, -1.0)]
                else:
                    heights = [(span**2 + other**2 - e**2, 2 * (e - other), 0.0)]
                heights = np.array(heights) / (2 * span)
                to = on[1 - line] - e
                to = to[np.abs(to) > _NONE]
                rays = np.column_stack([-e * span / to, span / to, np.zeros(len(to))])
                heights = np.vstack([heights, rays])
                limits.append(heights if line == 0 else np.array([span, 0.0, 0.0]) - heights)
            yield start, end, _crossings(np.vstack(limits))

    # What the edges take.

    def _families(self):
        """Every family of loads as (its function, its start and its end, the places where its shares may change):
        together, the whole panel. The function gives for places along the family a row of labels, the same where the
        shares keep their form, and what the edges take there, as (edges, places along them, three values each)."""
        if self.lines is not None:
            for piece in self._across_pieces():
                yield self._across, *piece
        else:
            for edge in range(len(self.ends)):
                yield self._beside(edge, -1.0)
                yield self._beside(edge, 1.0)
        for point, feet in self._edge_ends():
            first, last = self._beyond(point, feet)
            if last - first > _NONE:
                yield self._around(point, feet)

    def _edge_ends(self):
        """The ends of the edges, each with the (edge, place along it) of every edge that ends there."""
        found = []
        for edge in range(len(self.ends)):
            for point, place in zip(self.ends[edge], (0.0, self.length[edge])):
                feet = next((feet for p, feet in found if np.linalg.norm(p - point) <= _NONE), None)
                if feet is None:
                    found.append((point, feet := []))
                feet.append((edge, place))
        return found

    def _beyond(self, point, feet):
        """The first and the last angle of the directions from an end that lead past the end of every edge there."""
        angles = []
        for edge, place in feet:
            x, y = self.along[edge] if place else -self.along[edge]
            angles.append(np.arctan2(y, x))
        turns = (np.array(angles) - angles[0] + np.pi) % (2.0 * np.pi) - np.pi
        return angles[0] + turns.max() - np.pi / 2.0, angles[0] + turns.min() + np.pi / 2.0

    def area_shares(self) -> list[dict]:
        """What each edge takes of a uniform load of one per area over the outline, or over the opening where one is
        given: "stretches", the (start, end, values at the start, the middle and the end) of each stretch of the edge,
        three values each per length, and "points", the (place, values) of what it takes at a point, by the distance
        along the edge."""
        shares = [{"stretches": [], "points": []} for _ in self.ends]
        for family, start, end, places in self._families():
            starts, ends = _pieces(family, start, end, places)
            for edge, first, last, values in _settled(family, starts, ends):
                if edge >= 0 and np.abs(values).max() > _AREA_ERROR**2:
                    if values.ndim == 1:
                        shares[edge]["points"].append((first, values))
                    else:
                        shares[edge]["stretches"].append((first, last, values))
        # A width is a length, and an offset times it an area. Places are given along the edge as it was drawn.
        scale = self.size**2 * np.array([1.0, self.size, self.size])
        return [
            {
                "stretches": [(a * drawn, b * drawn, v * scale / drawn) for a, b, v in _joined(share["stretches"])],
                "points": [(at * drawn, v * scale) for at, v in _gathered(share["points"])],
            }
            for share, drawn in zip(shares, self.given / self.length)
        ]

    def point_shares(self, point) -> list[tuple]:
        """What each edge takes of a load of one at a point: (edge, distance along it, its share and the offsets). Edges
        as near to the point as each other take equal parts."""
        p = (np.asarray(point, dtype=float) - self.origin) / self.size
        places = np.clip(((p - self.ends[:, 0]) * self.along).sum(axis=1), 0.0, self.length)
        feet = self.ends[:, 0] + places[:, None] * self.along
        distance = np.linalg.norm(p - feet, axis=1)
        nearest = np.flatnonzero(distance <= distance.min() + _NONE)
        shares = []
        for edge in nearest:
            r, foot = distance[edge], feet[edge]
            far, others = 0.0, []
            if r > _NONE and not self.one_line:
                own = [other for other in nearest if np.linalg.norm(feet[other] - foot) <= _NONE]
                far, others = self._far_shares(p, foot, r, own)
            offset = p - foot if self.one_line else np.zeros(2)
            shares.append((edge, places[edge], np.array([1.0 - far, *offset])))
            shares += others
        scale, drawn = np.array([1.0, self.size, self.size]) / len(nearest), self.given / self.length
        return [(int(edge), float(at * drawn[edge]), values * scale) for edge, at, values in shares]

    def _far_shares(self, p, foot, r, own):
        """The share of a load at p that leaves its nearest point, `foot` at a distance r, and the edges it goes to: two
        that the line meets where they join take half each."""
        met, nearest = [], np.inf
        while True:
            left_out = own + [edge for edge, _ in met]
            distance, opposite, at = (found[0] for found in self._opposite(foot[None], (p - foot)[None] / r, left_out))
            if opposite < 0 or distance > nearest + _NONE:
                break
            nearest = distance
            met.append((opposite, at))
        if met:
            return r / nearest, [(edge, at, _areas(np.array([r / nearest / len(met)]))[0]) for edge, at in met]
        if self.lines is None:
            return 0.0, []
        other = 1 - self.lines["on"][own[0]]
        height = (p @ self.lines["y"] - self.lines["y0"]) / self.lines["span"]
        far = height if other else 1.0 - height
        edge, _, at = (found[0] for found in self._nearest_on(other, np.array([p @ self.lines["x"]])))
        return far, [(edge, at, _areas(np.array([far]))[0])]


def _turned(vectors):
    """Vectors turned a quarter to the left."""
    vectors = np.asarray(vectors, dtype=float)
    return np.stack([-vectors[..., 1], vectors[..., 0]], axis=-1)


def _areas(areas):
    """Shares of an area alone, without an offset."""
    return np.column_stack([areas, np.zeros_like(areas), np.zeros_like(areas)])


def _first_least(distances):
    """The first of the least distances of each row: of two that differ by rounding alone, always the same one."""
    return (distances <= distances.min(axis=1)[:, None] + 1e-12).argmax(axis=1)


def _crossings(limits):
    """The places where two of some quadratics are equal, given by their coefficients from the constant on. Where two
    touch without crossing, rounding may leave them a hair apart: the place where they are nearest is taken."""
    one, two = np.triu_indices(len(limits), 1)
    c, b, a = (limits[one] - limits[two]).T
    size = np.abs(limits).max(initial=1.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        inside = b * b - 4.0 * a * c
        root = np.sqrt(np.where(inside < 0.0, np.where(inside > -1e-9 * size, 0.0, np.nan), inside))
        # The root without a loss of digits, and the other from the product of the two.
        q = -(b + np.where(b < 0.0, -root, root)) / 2.0
        places = np.concatenate([q / a, c / q])
    return places[np.isfinite(places)]


def _inside(corners, o, v, low, high, power):
    """The area and the first moment, by the distance along the ray, of the part of a polygon between two distances
    along each of n rays; and its state, which side each ray crosses, whether inside the two distances. power: 1 for
    parallel rays, 2 for rays that spread from a point. corners: the polygon's, counter-clockwise."""
    to = corners[None] - o[:, None]
    across = v[:, None, 0] * to[..., 1] - v[:, None, 1] * to[..., 0]
    along = (to * v[:, None]).sum(axis=-1)
    next_across, next_along = np.roll(across, -1, axis=1), np.roll(along, -1, axis=1)
    # Out of the polygon (1) or into it (-1) through each side, or past it (0).
    way = np.where((across > 0.0) != (next_across > 0.0), np.where(next_across > across, 1, -1), 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        distance = np.where(way != 0, (across * next_along - along * next_across) / (across - next_across), 0.0)
    low, high = low[:, None], high[:, None]
    ends = np.minimum(np.maximum(distance, low), high)
    area, moment = (
        (way * (np.where(way != 0, ends, 0.0) ** p - np.where(way != 0, low, 0.0) ** p)).sum(axis=1) / p
        for p in (power, power + 1)
    )
    # A side along one of the two distances, as the one a bearing edge lies on, is always on the same side of it.
    return area, moment, way * np.where(distance <= low + _NONE, 1, np.where(distance < high - _NONE, 2, 3))


def _pieces(family, start, end, places):
    """The pieces of a family's range where its shares keep their form, as their starts and ends: between the places
    where they may change, those next to each other with the same labels in one."""
    places = np.unique(np.concatenate([[start, end], places[(places > start) & (places < end)]]))
    places = places[np.concatenate([[True], np.diff(places) > 1e-12])]
    if len(places) < 2:
        return np.zeros(0), np.zeros(0)
    labels = family((places[1:] + places[:-1]) / 2)[0]
    new = np.concatenate([[True], (labels[1:] != labels[:-1]).any(axis=1)])
    starts = places[:-1][new]
    return starts, np.concatenate([starts[1:], places[-1:]])


def _settled(family, starts, ends):
    """What the edges take of some pieces of a family, as (edge, start, end, values): along a stretch, the quadratic with
    the same total and the same resultant as the shares, by its values at the start, the middle and the end; or the
    total at a point, where a whole piece goes to one. A piece is halved until the quadratics follow the shares."""
    found = []
    wholes = _quadratics(family, starts, ends)
    for left in range(16, -1, -1):
        if not len(starts):
            break
        middles = (starts + ends) / 2.0
        starts, ends = np.column_stack([starts, middles]).ravel(), np.column_stack([middles, ends]).ravel()
        halves = _quadratics(family, starts, ends)
        done = np.ones(len(middles), dtype=bool) if left == 0 else _follow(wholes, halves)
        for edges, lows, highs, moving, totals, values in wholes:
            for k in np.flatnonzero(done):
                share = values[k] if moving[k] else totals[k]
                found.append((int(edges[k]), float(lows[k]), float(highs[k]), share))
        on = np.repeat(~done, 2)
        starts, ends, wholes = starts[on], ends[on], [tuple(column[on] for column in half) for half in halves]
    return found


def _quadratics(family, starts, ends):
    """What the edges take of each of some pieces of a family, from its shares at Gauss points: for each of the edges
    that take a part, (the edge, the start and the end of the stretch along it, whether it is one and not a point, the
    totals, the values at the start, the middle and the end), a row for each piece."""
    half = (ends - starts)[:, None] / 2.0
    # At its very ends a piece may have the form of the next: where it starts and ends along an edge is taken from two
    # places a hair inside it.
    hair = np.array([1e-7, 2e-7])
    places = (starts + ends)[:, None] / 2.0 + half * np.concatenate([hair - 1.0, _NODES, 1.0 - hair])
    found = []
    for edges, at, shares in family(places.ravel())[1]:
        at, shares = at.reshape(places.shape), shares.reshape(*places.shape, 3)
        parts = shares[:, 2:-2] * (half * _WEIGHTS)[..., None]
        first, last = 2.0 * at[:, 0] - at[:, 1], 2.0 * at[:, -2] - at[:, -1]
        low, high = np.minimum(first, last), np.maximum(first, last)
        moving = high - low > 1e-11
        length = np.where(moving, high - low, 1.0)[:, None]
        basis = np.polynomial.legendre.legvander((2.0 * at[:, 2:-2] - (low + high)[:, None]) / length, 2)
        coefficients = np.einsum("pgk,pgv->pkv", basis, parts) * np.array([[1.0], [3.0], [5.0]]) / length[..., None]
        found.append((edges.reshape(places.shape)[:, 2], low, high, moving, parts.sum(axis=1), _AT_ENDS @ coefficients))
    return found


def _follow(wholes, halves):
    """Which pieces give each edge the same as their two halves do."""
    ok = np.ones(len(wholes[0][0]), dtype=bool)
    for (_, low, high, moving, totals, values), (_, lows, highs, _, half_totals, half_values) in zip(wholes, halves):
        ok &= np.abs(totals - half_totals[::2] - half_totals[1::2]).max(axis=1) <= _AREA_ERROR
        for k in (0, 1):
            a, b = lows[k::2], highs[k::2]
            places = np.column_stack([a, (a + b) / 2.0, b])
            with np.errstate(divide="ignore", invalid="ignore"):
                apart = np.abs(_at((low[:, None], high[:, None], values), places) - half_values[k::2]).max(axis=(1, 2))
            ok &= ~moving | (apart <= _WIDTH_ERROR)
    return ok


def _at(stretch, places):
    """The values at some places of the quadratic of a stretch, or a row of places of each of several."""
    start, end, values = stretch
    t = ((2.0 * places - start - end) / (end - start))[..., None]
    first, middle, last = (values[..., k, :][..., None, :] for k in range(3))
    return first * t * (t - 1.0) / 2.0 + middle * (1.0 - t * t) + last * t * (t + 1.0) / 2.0


def _joined(stretches):
    """The sum of overlapping stretches, as stretches one after the other, those that one quadratic follows in one."""
    places = np.unique([place for start, end, _ in stretches for place in (start, end)])
    cuts = places[np.concatenate([[True], np.diff(places) > 1e-10])] if len(places) else []
    found = []
    for start, end in zip(cuts, cuts[1:]):
        middle = (start + end) / 2.0
        here = [stretch for stretch in stretches if stretch[0] < middle < stretch[1]]
        if not here:
            continue
        places = np.array([start, middle, end])
        values = sum(_at(stretch, places) for stretch in here)
        if found and found[-1][1] == start and np.abs(_at(found[-1], places) - values).max() <= 1e-9:
            first = found[-1][0]
            found[-1] = (first, end, _at(found[-1], np.array([first, (first + end) / 2.0, end])))
        else:
            found.append((start, end, values))
    return found


def _gathered(points):
    """The sum of what an edge takes at each of its points."""
    found = []
    for at, values in points:
        k = next((k for k, (place, _) in enumerate(found) if abs(place - at) <= _NONE), None)
        if k is None:
            found.append((at, values))
        else:
            found[k] = (found[k][0], found[k][1] + values)
    return found
