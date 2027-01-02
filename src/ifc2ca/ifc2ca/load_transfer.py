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

"""The loads of load-transfer panels, passed on to the curve connections they bear on.

A panel is an IfcStructuralSurfaceMember that is USERDEFINED with the ObjectType LOAD_TRANSFER: cladding, a deck that
is not modelled, or the surface a wind load acts on. It has no stiffness, so it is no member of the analysis and is not
meshed. It bears on its curve connections that also join another member or are restrained to the ground, along the part
of their lines that lies on it; one joined to panels alone takes nothing. Its loads, its weight where it has a material
and a thickness, and the loads on the connections joined to panels alone are shared among those (bearing_edges), and
each connection passes its part on to its members and its support as any load on it.

A connection keeps what it is given under "line_loads", each {"from": the ref_id of what the load comes from, "loads":
the forces and the moments per load case, in global axes, "stretches": [(start, end, and the values at the start, the
middle and the end)], "points": [(place, value)]}: along a stretch, the load per length is the quadratic through those
values times the loads, and at a point the load is the value times them. Places are distances along the connection."""

from __future__ import annotations

import logging
from functools import lru_cache

import numpy as np

from .bearing_edges import DRAWN, BearingEdges
from .errors import Ifc2CAError, message_name
from .geometry import (
    geometry_distance,
    line_stretches_met,
    point_distance,
    points_inside_line,
    polygon_area,
    polygon_plane,
    rings,
)
from .loads import FORCES, MOMENTS
from .units import Units

logger = logging.getLogger(__name__)

# A line load on a connection joined to panels alone is passed on in this many equal pieces.
_LINE_PIECES = 100
# A moment lost that is less than this share of the load times the panel's size is not worth a word.
_LOST = 1e-4


def is_panel(member: dict) -> bool:
    """Whether a parsed member is a load-transfer panel."""
    return member["geometry_type"] == "Face" and member["ObjectType"] == "LOAD_TRANSFER"


def reach(panel: dict, tolerance: float) -> float:
    """How far from a panel a point may be and still lie on it: as a panel is not meshed, its edges need not meet the
    connections to the model's tolerance, but as a file draws them, to a millimetre or a few."""
    return max(tolerance, DRAWN * float(np.linalg.norm(np.ptp(np.asarray(panel["geometry"], dtype=float), axis=0))))


def pass_loads(
    units: Units, panels: list[dict], members: list[dict], connections: list[dict], cases: list[str], tolerance: float
) -> tuple[list[dict], np.ndarray]:
    """Pass the loads of the panels on to the connections they bear on ("line_loads"). Returns the connections of the
    analysis, without those joined to panels alone that hold nothing, and the moment lost in each load case, about
    global x, y and z: where a panel has no bearing edge opposite a part of its load, the nearest edge takes that part
    without the moment of moving it there. Each panel that loses a moment is named in a warning, and so are the
    connections that join a loaded panel to members or to the ground and take nothing. cases: the load cases' names."""
    joined = {rel["related_connection"] for member in members for rel in member["connections"]}
    to_panels = {rel["related_connection"] for panel in panels for rel in panel["connections"]}
    bearing = {
        conn["ref_id"]: conn
        for conn in connections
        if conn["geometry_type"] == "Edge" and (conn["ref_id"] in joined or holds(conn))
    }
    alone = {conn["ref_id"]: conn for conn in connections if conn["ref_id"] in to_panels - joined and not holds(conn)}
    passing = [_Panel(panel, bearing, tolerance, len(cases)) for panel in panels]
    _warn_idle(passing, [conn for conn in connections if conn["ref_id"] in joined or holds(conn)])
    for panel in passing:
        if panel.member["loads"] is not None:
            panel.pass_area(_vectors(panel.member["loads"], FORCES, len(cases)))
    for conn in alone.values():
        if conn["loads"] is not None:
            _pass_connection_loads(conn, passing, len(cases))
    _warn_lost(units, passing, cases)
    lost = sum((panel.lost for panel in passing), np.zeros((len(cases), 3)))
    return [conn for conn in connections if conn["ref_id"] not in alone], lost


def loads_along(conn: dict, count: int) -> dict:
    """The loads along a curve connection in count load cases: {"start": its first point, "along": its direction,
    "loads": [{"values": the force and the moment for each load case, six components, "stretches", "points"}]}: those
    the panels pass on to it ("line_loads"), and those the file states on it, the same all along it."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    length = float(np.linalg.norm(b - a))
    found = list(conn.get("line_loads", []))
    if conn["loads"] is not None:
        whole = [(0.0, length, 1.0, 1.0, 1.0)]
        found.append({"loads": conn["loads"]["loadsLC"], "stretches": whole, "points": []})
    none = [0.0] * count
    loads = [
        {
            "values": [tuple(map(float, c)) for c in zip(*(load["loads"].get(k, none) for k in FORCES + MOMENTS))],
            "stretches": [tuple(stretch) for stretch in load["stretches"]],
            "points": [tuple(point) for point in load["points"]],
        }
        for load in found
    ]
    return {"start": tuple(a.tolist()), "along": tuple(((b - a) / length).tolist()), "loads": loads}


def holds(conn: dict) -> bool:
    """Whether a connection's own condition holds it to the ground in any direction, rigidly or by a spring."""
    return any((conn["appliedCondition"] or {}).values())


def _vectors(loads: dict, names: tuple, count: int) -> np.ndarray:
    """An item's loads per load case (loadsLC) as vectors, a row for each of count cases."""
    return np.column_stack([loads["loadsLC"].get(name, np.zeros(count)) for name in names])


def _pass_connection_loads(conn: dict, panels: list, count: int):
    """Pass the loads on a connection joined to panels alone on to the edges those bear on: a point load where it acts,
    a line load piece by piece. Panels that meet there share it equally."""
    where = message_name(conn["ref_id"], conn.get("Name"))
    here = [panel for panel in panels if conn["ref_id"] in panel.related]
    if conn["geometry_type"] == "Face" or set(conn["loads"]["loadsLC"]) - set(FORCES):
        raise Ifc2CAError(
            f"{where}: it joins LOAD_TRANSFER members alone, which pass on the forces at a point connection or along a "
            "curve connection, and no moment or load on a surface connection. Put the load on the members themselves."
        )
    forces = _vectors(conn["loads"], FORCES, count)
    geometry = np.asarray(conn["geometry"], dtype=float)
    places = [geometry]
    if conn["geometry_type"] == "Edge":
        forces = forces * float(np.linalg.norm(geometry[1] - geometry[0])) / _LINE_PIECES
        parts = (np.arange(_LINE_PIECES) + 0.5) / _LINE_PIECES
        places = geometry[0] + parts[:, None] * (geometry[1] - geometry[0])
    for place in places:
        under = [panel for panel in here if point_distance(place, panel.member) <= panel.reach]
        if not under:
            raise Ifc2CAError(f"{where}: part of it lies on none of the LOAD_TRANSFER members it joins, with its load.")
        for panel in under:
            panel.pass_point(conn["ref_id"], place, forces / len(under))


class _Panel:
    """A load-transfer panel with the edges it bears on."""

    def __init__(self, member: dict, bearing: dict, tolerance: float, count: int):
        self.member = member
        self.where = message_name(member["ref_id"], member.get("Name"))
        self.polygon = rings(member)
        self.related = {rel["related_connection"] for rel in member["connections"]}
        normal, self.origin = polygon_plane(self.polygon)
        side = self.polygon[0][1] - self.origin
        x = side / np.linalg.norm(side)
        self.axes = np.array([x, np.cross(normal, x)])
        self.reach = reach(member, tolerance)
        self.edges = self._bearing_edges(bearing, tolerance)
        self.lost = np.zeros((count, 3))
        self.carried = 0.0

    def _bearing_edges(self, bearing: dict, tolerance: float) -> list[dict]:
        """The edges the panel bears on, each {"ends": its two ends, "on": [(connection, where the edge starts along it,
        1 or -1 for the edge's way along it)]}: the stretches of the bearing connections' lines on the panel, cut where
        others on the same line begin or end, so that an edge is on every connection that lies there. A connection that
        joins the panel and lies on no part of it raises Ifc2CAError, as its share of the load would go to the others
        without a word; one farther from the panel is a gap of the model (connectivity.relation_gaps)."""
        stretches, shortest = [], 3 * self.reach
        for ref in sorted(self.related & set(bearing)):
            conn = bearing[ref]
            met = [(a, b) for a, b in line_stretches_met(self.member, conn, self.reach) if b - a > shortest]
            eccentric = any(r["eccentricity"] for r in self.member["connections"] if r["related_connection"] == ref)
            near = geometry_distance(conn, self.member) <= self.reach
            if not met and (eccentric or near):
                why = (
                    "is related to it with an eccentricity, which ifc2ca does not read for a LOAD_TRANSFER member"
                    if eccentric
                    else "joins it to a member or to the ground, and does not lie along it"
                )
                raise Ifc2CAError(
                    f"{self.where}: {message_name(ref, conn.get('Name'))} {why}. Draw the connection along the edge of "
                    "the LOAD_TRANSFER member that bears on it, or remove the relationship if none does."
                )
            a, b = np.asarray(conn["geometry"], dtype=float)
            u = (b - a) / np.linalg.norm(b - a)
            stretches += [(conn, a, u, start, end) for start, end in met]
        every_end = np.array([a + t * u for _, a, u, *ends in stretches for t in ends]).reshape(-1, 3)
        edges = []
        for conn, a, u, start, end in stretches:
            line = {"geometry": [a + start * u, a + end * u]}
            inside = [float((p - a) @ u) for p in points_inside_line(every_end, line, self.reach)]
            cuts = [start]
            for t in sorted(inside):
                if t - cuts[-1] > shortest and end - t > shortest:
                    cuts.append(t)
            for first, last in zip(cuts, [*cuts[1:], end]):
                _add_edge(edges, (a + first * u, a + last * u), conn, (first, last), self.reach)
        return edges

    def _flat_edges(self) -> tuple[tuple, tuple]:
        """The ends of the bearing edges and the corners of the outline in the panel's plane (_flat), as BearingEdges
        takes them. A panel without a bearing edge raises Ifc2CAError."""
        if not self.edges:
            raise Ifc2CAError(
                f"{self.where}: it is a LOAD_TRANSFER member with a load and no edge to pass it to. Join the "
                "IfcStructuralCurveConnection along each edge it bears on to the member there as well, or restrain it."
            )
        ends = tuple(tuple(self._flat(p) for p in edge["ends"]) for edge in self.edges)
        return ends, tuple(self._flat(p) for p in self.polygon[0])

    def _edge_shares(self) -> list[dict]:
        """What each edge takes of a load of one per area over the panel: of one over its outline, less those over its
        openings."""
        flat = self._flat_edges()
        shares = [{"stretches": list(s["stretches"]), "points": list(s["points"])} for s in _area_shares(*flat)]
        for ring in self.polygon[1:]:
            opening = [self._flat(p) for p in ring]
            twice_area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(opening, opening[1:] + opening[:1]))
            less = _area_shares(*flat, tuple(opening if twice_area > 0.0 else opening[::-1]))
            for share, out in zip(shares, less):
                share["stretches"] += [(a, b, -values) for a, b, values in out["stretches"]]
                share["points"] += [(at, -values) for at, values in out["points"]]
        return shares

    def _flat(self, point) -> tuple[float, float]:
        """A point in the panel's plane, from its first corner along its first side and across it, to a nanometre, so
        that panels of one shape have the same points."""
        x, y = self.axes @ (point - self.origin)
        return round(float(x), 9), round(float(y), 9)

    def pass_area(self, forces: np.ndarray):
        """Pass a force per area over the whole panel, a row of forces for each load case, on to the bearing edges."""
        moment = np.zeros(3)
        shares = self._edge_shares()
        area, _, centroid = polygon_area(self.polygon)
        # The edges take the whole area to rounding: the force is kept to the last digits.
        carried = sum((b - a) * (v[0] + 4 * v[1] + v[2])[0] / 6 for share in shares for a, b, v in share["stretches"])
        carried += sum(v[0] for share in shares for _, v in share["points"])
        if not abs(carried - area) <= 1e-5 * area:
            raise Ifc2CAError(
                f"{self.where}: its edges take {carried:.6g} m2 of its {area:.6g} m2, a fault of ifc2ca. Please report "
                "it with the file."
            )
        for edge, share in zip(self.edges, shares):
            start, end = edge["ends"]
            u = (end - start) / np.linalg.norm(end - start)
            # Simpson's rule, exact for a quadratic times the place along the edge.
            for a, b, values in share["stretches"]:
                for place, weight, value in zip((a, (a + b) / 2, b), (1, 4, 1), values):
                    moment += (b - a) * weight / 6 * (value[0] * (start + place * u) + value[1:] @ self.axes)
            for place, value in share["points"]:
                moment += value[0] * (start + place * u) + value[1:] @ self.axes
            self._load(edge, self.member["ref_id"], forces * area / carried, share["stretches"], share["points"])
        self.carried += area * float(np.linalg.norm(forces, axis=1).max(initial=0.0))
        self.lost += np.cross(area * centroid - moment * area / carried, forces)

    def pass_point(self, source: str, point: np.ndarray, forces: np.ndarray):
        """Pass a force at a point of the panel, a row for each load case, on to the bearing edges."""
        moment = np.zeros(3)
        for k, place, value in BearingEdges(*self._flat_edges()).point_shares(self._flat(point)):
            start, end = self.edges[k]["ends"]
            at = start + place * (end - start) / np.linalg.norm(end - start)
            moment += value[0] * at + value[1:] @ self.axes
            self._load(self.edges[k], source, forces, [], [(place, value)])
        self.carried += float(np.linalg.norm(forces, axis=1).max(initial=0.0))
        self.lost += np.cross(point - moment, forces)

    def _load(self, edge: dict, source: str, forces: np.ndarray, stretches: list, points: list):
        """Add an edge's share of a load to the connections it is on, in equal parts: its force, and the moment of its
        offsets from the edge, those along it, which only a load past its ends has, apart from those across it."""
        along = (edge["ends"][1] - edge["ends"][0]) / np.linalg.norm(edge["ends"][1] - edge["ends"][0])
        across = np.cross(np.cross(*self.axes), along)
        # The offsets, which are given along the panel's axes, along the edge's.
        turn = np.eye(3)
        turn[1:, 1:] = self.axes @ np.array([along, across]).T
        stretches, points = [(a, b, v @ turn) for a, b, v in stretches], [(at, v @ turn) for at, v in points]
        vectors = [(FORCES, forces)] + [(MOMENTS, np.cross(axis, forces)) for axis in (along, across)]
        for conn, place, way in edge["on"]:
            for k, (names, values) in enumerate(vectors):
                shape = {
                    "stretches": [_along(place, way, a, b, v[:, k] / len(edge["on"])) for a, b, v in stretches],
                    "points": [[float(place + way * at), float(v[k]) / len(edge["on"])] for at, v in points],
                }
                _add_line_load(conn, source, names, values, shape)


@lru_cache(maxsize=1024)
def _area_shares(ends: tuple, corners: tuple, opening: tuple | None = None) -> list[dict]:
    """BearingEdges.area_shares, kept for the panels of the same shape: a building has few shapes."""
    return BearingEdges(ends, corners, opening).area_shares()


def _along(place: float, way: int, start: float, end: float, values: np.ndarray) -> list[float]:
    """A stretch of an edge as one of the connection it is on: its start and end, and the three values between."""
    if way < 0:
        start, end, values = -end, -start, values[::-1]
    return [float(v) for v in (place + start, place + end, *values)]


def _add_line_load(conn: dict, source: str, names: tuple, values: np.ndarray, shape: dict):
    """Add a load to a connection's "line_loads", unless it is zero; the points of one source are kept together."""
    loads = {name: column for name, column in zip(names, values.T) if column.any()}
    sizes = [abs(v) for *_, v in shape["points"]] + [abs(v) for s in shape["stretches"] for v in s[2:]]
    if not loads or max(sizes, default=0.0) <= 1e-9:
        return
    line_loads = conn.setdefault("line_loads", [])
    for found in line_loads:
        same = found["from"] == source and found["loads"].keys() == loads.keys()
        if same and all(np.array_equal(found["loads"][name], loads[name]) for name in loads):
            found["stretches"] += shape["stretches"]
            found["points"] += shape["points"]
            return
    line_loads.append({"from": source, "loads": loads, **shape})


def _add_edge(edges: list, ends: tuple, conn: dict, places: tuple, near: float):
    """Add a stretch of a connection's line to the edges, or the connection to the edge whose ends are near its own."""
    for edge in edges:
        for way, (start, end) in ((1, edge["ends"]), (-1, edge["ends"][::-1])):
            if np.linalg.norm(start - ends[0]) <= 2 * near and np.linalg.norm(end - ends[1]) <= 2 * near:
                edge["on"].append((conn, places[0] if way > 0 else places[1], way))
                return
    edges.append({"ends": ends, "on": [(conn, places[0], 1)]})


def _warn_idle(panels: list, connections: list[dict]):
    """Warn of the point and surface connections, among those that join a member or hold to the ground, that join a loaded
    panel away from every edge it bears on: a panel passes its load to curve connections alone."""
    idle = {}
    for panel in panels:
        for conn in connections if panel.member["loads"] is not None else ():
            if conn["ref_id"] in panel.related and conn["geometry_type"] != "Edge":
                edges = [{"geometry": edge["ends"], "geometry_type": "Edge"} for edge in panel.edges]
                if all(geometry_distance(conn, edge) > panel.reach for edge in edges):
                    idle[conn["ref_id"]] = message_name(conn["ref_id"], conn.get("Name"))
    if idle:
        logger.warning(
            "\n".join(
                [
                    f"{len(idle)} point or surface connection(s) join a LOAD_TRANSFER member and take nothing of its load, "
                    "which goes to curve connections along its edges alone:",
                    *idle.values(),
                ]
            )
        )


def _warn_lost(units: Units, panels: list, cases: list[str]):
    """Warn of the panels that lose a moment of their load, with the largest of any load case."""
    lines = []
    for panel in panels:
        moments = np.linalg.norm(panel.lost, axis=1)
        size = float(np.linalg.norm(np.ptp(panel.polygon[0], axis=0)))
        if len(cases) and moments.max() > _LOST * panel.carried * size:
            case = int(moments.argmax())
            lines.append(f"{panel.where}: {units.shown(float(moments[case]), 'TORQUEUNIT')} in {cases[case]}")
    if lines:
        logger.warning(
            "\n".join(
                [
                    f"{len(lines)} LOAD_TRANSFER member(s) lose some of the moment of their load: no bearing edge lies "
                    "opposite a part of it, in line with the nearest, to share it with. The largest moment lost by each "
                    "in a load case:",
                    *lines,
                ]
            )
        )
