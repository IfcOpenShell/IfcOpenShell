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

"""Relations between the nodes of members, connections and the ground, written once each.

Each member and each connection is meshed with its own nodes. A member is tied to a connection node by node,
along the axes of their relationship, and a connection with an applied condition is restrained to the ground
along its own axes. Along a connection those ties form a star around each connection node. Where connections
meet, at a corner shared by several joints or by two supports, the ties close a loop, and the last relation of
the loop repeats what the others already impose. Code_Aster refuses a redundant relation.

So at each point where connections end, or where two lines of one member cross, the ties and restraints are
taken row by row over the nodes at that point and the ground, each row a linear equation along its axis, and a
row is kept only when the rows kept before it do not already imply it. Translations and rotations are taken
apart, relations on all three axes of a kind before those on fewer. Where the axes of the relations on fewer
axes are at right angles to each other, as the model's own are, the equations part by axis and a spanning tree of
the ties along each axis keeps the same rows; that is quicker, and taken there.
"""

from __future__ import annotations

import logging

import numpy as np

from .runtime import DEPENDENT as _DEPENDENT
from .runtime import GROUND
from .runtime import redundant_by_rank as _redundant_by_rank

logger = logging.getLogger(__name__)

DOF_NAMES = ("dx", "dy", "dz", "drx", "dry", "drz")
_KINDS = {"T": ("dx", "dy", "dz"), "R": ("drx", "dry", "drz")}

# Points closer than this fraction of the model's extent are the same point.
RELATIVE_TOLERANCE = 1e-6


def _dofs(name: str) -> tuple[str, str, str]:
    return ("DX", "DY", "DZ") if name in _KINDS["T"] else ("DRX", "DRY", "DRZ")


def _kind(name: str) -> str:
    return "T" if name in _KINDS["T"] else "R"


class _UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, node):
        self.parent.setdefault(node, node)
        while self.parent[node] != node:
            self.parent[node] = self.parent[self.parent[node]]
            node = self.parent[node]
        return node

    def union(self, a, b) -> bool:
        """Join the parts of a and b. False if they were joined already."""
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False
        self.parent[root_b] = root_a
        return True


def _axis_index(axes: list, axis) -> int:
    """The index of the axis in a list of unit axes, either sense, appending it when it is new. Two axes are the
    same when their directions differ by less than about 1e-4 radians (their cosine is within 5e-9 of one)."""
    v = np.asarray(axis, dtype=float)
    v = v / np.linalg.norm(v)
    for i, known in enumerate(axes):
        if abs(float(np.dot(known, v))) >= 1 - 5e-9:
            return i
    axes.append(v)
    return len(axes) - 1


def model_tolerance(data: dict) -> float:
    points = []
    for item in data["members"] + data["connections"]:
        geometry = item["geometry"]
        points.extend([geometry] if item["geometry_type"] == "Vertex" else geometry)
    points = np.array(points, dtype=float)
    extent = float(np.linalg.norm(points.max(axis=0) - points.min(axis=0))) if len(points) else 1.0
    return RELATIVE_TOLERANCE * max(extent, 1.0)


def _complement(axes: list) -> list[tuple]:
    """Unit vectors spanning the directions orthogonal to all the given ones."""
    if not axes:
        return [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    _, singular, rows = np.linalg.svd(np.array(axes, dtype=float))
    rank = int(np.sum(singular > 1e-9 * singular[0]))
    return [tuple(float(v) if abs(v) > 1e-12 else 0.0 for v in row) for row in rows[rank:]]


class FreeConnectionsError(ValueError):
    """Relationships join members to connections their topology does not reach (relation_gaps)."""


def find_free_directions(data: dict, written_springs) -> None:
    """The directions of connection nodes that no relation, restraint or spring reaches.

    A joint whose relationships all release a rotation leaves the rotation of its own nodes connected to nothing,
    a zero pivot to Code_Aster. Each connection gets "free_directions": a list of (dofs, direction) pairs, empty
    where every direction is reached. written_springs(rel) tells whether the springs of a relationship are
    written to the model."""
    for conn in data["connections"]:
        if conn["geometry_type"] not in ("Vertex", "Edge"):
            conn["free_directions"] = []
            continue
        reached = {"T": [], "R": []}
        liaisons = conn["liaisons"]
        for name, axis in zip(liaisons["names"], liaisons["axes"]):
            reached[_kind(name)].append(axis)
        for i, stiffness in enumerate(conn["stiffnesses"]):
            if stiffness > 0:
                reached[_kind(DOF_NAMES[i])].append(conn["orientation"][i % 3])
        for rel in conn["related_members"]:
            if rel["eccentricity"]:
                # Unified with the connection node on all six degrees of freedom.
                reached["T"].extend(np.eye(3).tolist())
                reached["R"].extend(np.eye(3).tolist())
                continue
            for name, axis in zip(rel["liaisons"]["names"], rel["liaisons"]["axes"]):
                reached[_kind(name)].append(axis)
            if written_springs(rel):
                for i, stiffness in enumerate(rel["stiffnesses"]):
                    if stiffness > 0:
                        reached[_kind(DOF_NAMES[i])].append(rel["orientation"][i % 3])
        conn["free_directions"] = [
            (_dofs(_KINDS[kind][0]), direction) for kind in ("T", "R") for direction in _complement(reached[kind])
        ]


def _direction_name(direction) -> str:
    """x, y or z for a global axis, the components otherwise."""
    for name, axis in zip("xyz", np.eye(3)):
        if abs(abs(float(np.dot(direction, axis))) - 1.0) < 1e-9:
            return name
    return "(" + ", ".join(f"{float(v):.4g}" for v in direction) + ")"


def free_connections_report(data: dict) -> list[str]:
    """One line per connection that leaves directions free, naming them. Empty if none does."""
    lines = []
    for conn in data["connections"]:
        free = conn.get("free_directions") or []
        if not free:
            continue
        parts = []
        for dofs, kind in ((("DX", "DY", "DZ"), "translations along"), (("DRX", "DRY", "DRZ"), "rotations about")):
            names = [_direction_name(direction) for d, direction in free if tuple(d) == dofs]
            if names:
                parts.append(f"{kind} {', '.join(names)}")
        lines.append(f"{conn['ref_id'].replace('|', ' #')} '{conn.get('Name') or ''}': {' and '.join(parts)}")
    return lines


def _point_segment(p, a, b) -> float:
    ab = b - a
    denominator = float(ab @ ab)
    t = 0.0 if denominator == 0.0 else min(1.0, max(0.0, float((p - a) @ ab) / denominator))
    return float(np.linalg.norm(p - (a + t * ab)))


def _segment_segment(a, b, c, d) -> float:
    """The shortest distance between segments ab and cd."""
    u, v, w = b - a, d - c, a - c
    uu, uv, vv, uw, vw = float(u @ u), float(u @ v), float(v @ v), float(u @ w), float(v @ w)
    denominator = uu * vv - uv * uv
    if uu == 0.0 or vv == 0.0 or denominator <= 1e-12 * uu * vv:
        # A point, or parallel segments: the nearest pair includes an end of one of them.
        return min(_point_segment(a, c, d), _point_segment(b, c, d), _point_segment(c, a, b), _point_segment(d, a, b))
    s = min(1.0, max(0.0, (uv * vw - vv * uw) / denominator))
    t = min(1.0, max(0.0, (uu * vw - uv * uw) / denominator))
    distance = float(np.linalg.norm(a + s * u - (c + t * v)))
    return min(
        distance, _point_segment(a, c, d), _point_segment(b, c, d), _point_segment(c, a, b), _point_segment(d, a, b)
    )


def _plane(polygon):
    """A planar polygon's unit normal (Newell's method) and a point of it."""
    normal = np.zeros(3)
    for p, q in zip(polygon, np.roll(polygon, -1, axis=0)):
        normal += np.cross(p, q)
    return normal / np.linalg.norm(normal), polygon[0]


def _inside(point, polygon, normal) -> bool:
    """Whether a point of the polygon's plane lies inside it: crossings along a ray in the plane's projection."""
    drop = int(np.argmax(np.abs(normal)))
    keep = [i for i in range(3) if i != drop]
    x, y = point[keep]
    inside = False
    for p, q in zip(polygon[:, keep], np.roll(polygon[:, keep], -1, axis=0)):
        if (p[1] > y) != (q[1] > y) and x < p[0] + (y - p[1]) * (q[0] - p[0]) / (q[1] - p[1]):
            inside = not inside
    return inside


def _edges(polygon):
    return list(zip(polygon, np.roll(polygon, -1, axis=0)))


def _point_polygon(p, polygon) -> float:
    normal, origin = _plane(polygon)
    height = float((p - origin) @ normal)
    if _inside(p - height * normal, polygon, normal):
        return abs(height)
    return min(_point_segment(p, a, b) for a, b in _edges(polygon))


def _segment_polygon(a, b, polygon) -> float:
    normal, origin = _plane(polygon)
    ha, hb = float((a - origin) @ normal), float((b - origin) @ normal)
    if ha * hb <= 0.0 and ha != hb:
        crossing = a + (b - a) * ha / (ha - hb)
        if _inside(crossing, polygon, normal):
            return 0.0
    return min(
        _point_polygon(a, polygon),
        _point_polygon(b, polygon),
        *(_segment_segment(a, b, c, d) for c, d in _edges(polygon)),
    )


def geometry_distance(geometry_a, type_a: str, geometry_b, type_b: str) -> float:
    """The shortest distance between two items' topology: a Vertex (a point), an Edge (a segment) or a Face (a
    planar polygon), as parsed."""
    a, b = np.asarray(geometry_a, dtype=float), np.asarray(geometry_b, dtype=float)
    if type_a == "Face" and type_b != "Face":
        return geometry_distance(geometry_b, type_b, geometry_a, type_a)
    if type_b == "Vertex" and type_a != "Vertex":
        return geometry_distance(geometry_b, type_b, geometry_a, type_a)
    if type_a == "Vertex":
        if type_b == "Vertex":
            return float(np.linalg.norm(a - b))
        return _point_segment(a, *b) if type_b == "Edge" else _point_polygon(a, b)
    if type_a == "Edge":
        return _segment_segment(*a, *b) if type_b == "Edge" else _segment_polygon(*a, b)
    return min(
        *(_segment_polygon(p, q, b) for p, q in _edges(a)),
        *(_segment_polygon(p, q, a) for p, q in _edges(b)),
    )


def relation_gaps(data: dict) -> list[dict]:
    """The relationships that join a member to a connection its topology does not reach, farther apart than the
    model's tolerance: a member drawn short of its connection, or beside it. An IfcRelConnectsWithEccentricity
    states such an offset, and its relationships are left out. Each gap is a dict of the relationship, the
    member and the connection (ref_id and Name) and their distance, in the model's length unit."""
    tolerance = model_tolerance(data)
    connections = {conn["ref_id"]: conn for conn in data["connections"]}
    gaps = []
    for member in data["members"]:
        for rel in member["connections"]:
            if rel["eccentricity"]:
                continue
            conn = connections[rel["related_connection"]]
            distance = geometry_distance(
                conn["geometry"], conn["geometry_type"], member["geometry"], member["geometry_type"]
            )
            if distance > tolerance:
                gaps.append(
                    {
                        "relation": rel["ref_id"],
                        "member": member["ref_id"],
                        "member_name": member.get("Name"),
                        "connection": conn["ref_id"],
                        "connection_name": conn.get("Name"),
                        "distance": distance,
                    }
                )
    return gaps


def gaps_report(data: dict) -> list[str]:
    """One line per relation_gaps entry, naming the member, the connection and the relationship, and what to
    change, with the distance in the file's length unit. Empty if there is none."""
    unit = data.get("length_unit") or {"symbol": "m", "metres": 1.0}
    return [
        f"{gap['member'].replace('|', ' #')} '{gap['member_name'] or ''}' is "
        f"{gap['distance'] / unit['metres']:.6g} {unit['symbol']} from "
        f"{gap['connection'].replace('|', ' #')} '{gap['connection_name'] or ''}', which "
        f"{gap['relation'].replace('|', ' #')} relates it to. Join them where they meet, or relate them with an "
        "IfcRelConnectsWithEccentricity."
        for gap in relation_gaps(data)
    ]


def line_stretches_met(member: dict, conn: dict, tolerance: float) -> list[tuple[float, float]]:
    """The stretches of a curve connection's line that a member lies on, as (start, end) distances along the line
    from its first point: a curve member along the line, or a surface whose plane holds the line, inside it or on
    its border. A member across the line meets it at a point, no stretch."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    length = float(np.linalg.norm(b - a))
    u = (b - a) / length
    geometry = np.array(member["geometry"], dtype=float)

    def along(p) -> float:
        return min(length, max(0.0, float((p - a) @ u)))

    def off_line(p) -> float:
        return float(np.linalg.norm(p - a - ((p - a) @ u) * u))

    if member["geometry_type"] == "Edge":
        start, end = sorted(along(p) for p in geometry)
        on_line = all(off_line(p) <= tolerance for p in geometry)
        return [(start, end)] if on_line and end - start > tolerance else []
    if member["geometry_type"] != "Face":
        return []
    normal, origin = _plane(geometry)
    if abs(float((a - origin) @ normal)) > tolerance or abs(float((b - origin) @ normal)) > tolerance:
        return []
    # Inside the plane, the line goes in or out of the surface only where its border crosses or touches it.
    cuts = [along(p) for p in geometry if off_line(p) <= tolerance]
    cuts += [along(np.array(p)) for p in _crossings(_edges(geometry), conn, tolerance)]
    cuts = sorted({0.0, length, *cuts})
    met = []
    for start, end in zip(cuts, cuts[1:]):
        if end - start > tolerance and _point_polygon(a + (start + end) / 2 * u, geometry) <= tolerance:
            if met and met[-1][1] >= start - tolerance:
                start = met.pop()[0]
            met.append((start, end))
    return met


def _face_point_off(conn: dict, surfaces: list, tolerance: float):
    """A point of a surface connection that lies on none of the given surfaces of its plane, or None.

    In the connection's plane, the polygons' edges part it into strips, between the abscissae of their corners and
    of the points where two edges cross, and each strip into pieces, between the edges across the strip. No edge
    goes through a piece, so a piece lies on a surface wholly or not at all, and its middle tells which."""
    polygon = np.array(conn["geometry"], dtype=float)
    normal, origin = _plane(polygon)
    x_axis = (polygon[1] - polygon[0]) / np.linalg.norm(polygon[1] - polygon[0])
    y_axis = np.cross(normal, x_axis)
    edges = [
        (
            np.array([(p - origin) @ x_axis, (p - origin) @ y_axis]),
            np.array([(q - origin) @ x_axis, (q - origin) @ y_axis]),
        )
        for shape in [polygon, *surfaces]
        for p, q in _edges(np.array(shape, dtype=float))
    ]
    xs = {float(p[0]) for edge in edges for p in edge}
    for i, (p, q) in enumerate(edges):
        for r, s in edges[i + 1 :]:
            d, e = q - p, s - r
            cross = d[0] * e[1] - d[1] * e[0]
            if cross != 0.0:
                t = ((r[0] - p[0]) * e[1] - (r[1] - p[1]) * e[0]) / cross
                w = ((r[0] - p[0]) * d[1] - (r[1] - p[1]) * d[0]) / cross
                if 0.0 <= t <= 1.0 and 0.0 <= w <= 1.0:
                    xs.add(float(p[0] + t * d[0]))
    xs = sorted(xs)
    for x0, x1 in zip(xs, xs[1:]):
        if x1 - x0 <= tolerance:
            continue
        x = (x0 + x1) / 2
        ys = sorted(
            float(p[1] + (x - p[0]) * (q[1] - p[1]) / (q[0] - p[0]))
            for p, q in edges
            if min(p[0], q[0]) < x < max(p[0], q[0])
        )
        for y0, y1 in zip(ys, ys[1:]):
            point = origin + x * x_axis + (y0 + y1) / 2 * y_axis
            if y1 - y0 > tolerance and _inside(point, polygon, normal):
                if all(_point_polygon(point, np.array(s, dtype=float)) > tolerance for s in surfaces):
                    return point
    return None


def off_members_report(data: dict) -> list[str]:
    """One line per curve or surface connection that lies partly off the members related to it, naming it and a
    place of it off them, in the file's length unit: a line support running past its slab's corners or past the
    end of its beam, a line support that a beam only crosses, a surface support larger than its slab. A surface
    connection is held to the surfaces related to it in its own plane, where it has any: a surface support under
    a beam holds the beam's line alone. A connection related with an IfcRelConnectsWithEccentricity is left out."""
    tolerance = model_tolerance(data)
    unit = data.get("length_unit") or {"symbol": "m", "metres": 1.0}
    related = {}
    for member in data["members"]:
        for rel in member["connections"]:
            related.setdefault(rel["related_connection"], []).append((rel, member))

    def place(point) -> str:
        return "(" + ", ".join(f"{float(v) / unit['metres']:.6g}" for v in point) + f") {unit['symbol']}"

    lines = []
    for conn in data["connections"]:
        rels = related.get(conn["ref_id"], [])
        if not rels or any(rel["eccentricity"] for rel, _ in rels):
            continue
        where = f"{conn['ref_id'].replace('|', ' #')} '{conn.get('Name') or ''}'"
        if conn["geometry_type"] == "Edge":
            a, b = (np.array(p, dtype=float) for p in conn["geometry"])
            length = float(np.linalg.norm(b - a))
            reached = 0.0
            stretches = sorted(s for _, member in rels for s in line_stretches_met(member, conn, tolerance))
            for start, end in stretches + [(length, length)]:
                if start - reached > tolerance:
                    off = [a + (b - a) * reached / length, a + (b - a) * start / length]
                    lines.append(
                        f"{where}: its line from {place(off[0])} to {place(off[1])} lies on none of its members"
                    )
                reached = max(reached, end)
        elif conn["geometry_type"] == "Face":
            normal, origin = _plane(np.array(conn["geometry"], dtype=float))
            surfaces = [
                member["geometry"]
                for _, member in rels
                if member["geometry_type"] == "Face"
                and all(abs(float((np.array(p) - origin) @ normal)) <= tolerance for p in member["geometry"])
            ]
            point = _face_point_off(conn, surfaces, tolerance) if surfaces else None
            if point is not None:
                lines.append(f"{where}: its point {place(point)} lies on none of the surfaces related to it")
    return lines


def check_gaps(data: dict, check_connections: bool = True) -> None:
    """Raise FreeConnectionsError naming the relationships that join a member to a connection its topology does not
    reach (gaps_report), and the connections that lie partly off their members (off_members_report); with
    check_connections False, log them as a warning."""
    gaps, off = gaps_report(data), off_members_report(data)
    if not gaps and not off:
        return
    lines = []
    if gaps:
        lines += [f"{len(gaps)} relationship(s) join a member to a connection it does not reach:", *gaps]
    if off:
        lines += [
            f"{len(off)} connection(s) lie partly off the members related to them. Draw each within its members, "
            "or relate it to a member that lies there:",
            *off,
        ]
    if check_connections:
        raise FreeConnectionsError("\n".join(lines))
    logger.warning("\n".join(lines))


def has_springs(condition) -> bool:
    return bool(condition) and any(isinstance(v, float) and v > 0 for v in condition.values())


def plan_springs(data: dict) -> list[dict]:
    """The springs of curve connections, which the command file gives the stiffness of the length each node
    stands for, measured on the mesh it reads (runtime.line_spring_occurrences): {"cells", "line", "CARA", "VALE"}, a
    connection's springs to the ground on its point cells (K_TR_D_N) and a relationship's on its zero-length
    segments to the member (K_TR_D_L), each stiffness by length. A member that may meet only part of the line
    (partial_line_relations) has "stretches" as well, the (start, end) points of the stretches it lies on, which
    alone count in the lengths its nodes stand for. Sets "springs" on each curve connection, the (cell group, six
    stiffnesses) written as they are: zero on the point cells of a connection without springs to the ground."""
    tolerance = model_tolerance(data)
    members = {member["ref_id"]: member for member in data["members"]}
    partial = partial_line_relations(data)
    springs = []
    for conn in data["connections"]:
        if conn["geometry_type"] != "Edge":
            continue
        group = conn["groupName"]
        conn["springs"] = []
        if any(k > 0 for k in conn["stiffnesses"]):
            springs.append({"cells": group + "_0D", "line": group, "CARA": "K_TR_D_N", "VALE": conn["stiffnesses"]})
        else:
            conn["springs"] = [(group + "_0D", tuple(conn["stiffnesses"]))]
        a, b = (np.array(p, dtype=float) for p in conn["geometry"])
        u = (b - a) / np.linalg.norm(b - a)
        for rel in conn["related_members"]:
            if not rel["springGroupName"]:
                continue
            spring = {"cells": rel["springGroupName"], "line": group, "CARA": "K_TR_D_L", "VALE": rel["stiffnesses"]}
            if rel["relating_member"] in partial.get(conn["ref_id"], ()):
                stretches = line_stretches_met(members[rel["relating_member"]], conn, tolerance)
                spring["stretches"] = [tuple(tuple(float(v) for v in a + t * u) for t in s) for s in stretches]
            springs.append(spring)
    return springs


def _end_points(conn: dict) -> list:
    if conn["geometry_type"] == "Vertex":
        return [tuple(conn["geometry"])]
    if conn["geometry_type"] == "Edge":
        return [tuple(conn["geometry"][0]), tuple(conn["geometry"][1])]
    return []


def _cluster(points: list[tuple], tolerance: float) -> list[tuple]:
    """Distinct points among the given ones, in order of first appearance."""
    distinct = []
    kept = np.empty((len(points), 3))
    for point in points:
        if not (np.linalg.norm(kept[: len(distinct)] - point, axis=1) <= tolerance).any():
            kept[len(distinct)] = point
            distinct.append(point)
    return distinct


def _inside_edge(point, conn: dict, tolerance: float) -> bool:
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    ab = b - a
    t = float(np.dot(np.subtract(point, a), ab) / np.dot(ab, ab))
    if t * np.linalg.norm(ab) <= tolerance or (1 - t) * np.linalg.norm(ab) <= tolerance:
        return False
    return np.linalg.norm(a + t * ab - point) <= tolerance


def _border_points(face: dict, conn: dict, tolerance: float) -> list[tuple]:
    """The points of a surface's border that may lie on a curve connection's line: its corners, and the points of
    the line where a side of the border crosses it."""
    corners = [np.array(p, dtype=float) for p in face["geometry"]]
    return [tuple(p) for p in corners] + _crossings(list(zip(corners, corners[1:] + corners[:1])), conn, tolerance)


def _crossings(segments: list, conn: dict, tolerance: float) -> list[tuple]:
    """The points of a curve connection's line where a segment crosses it, within the tolerance. A segment along
    the line meets it at its ends alone, which are not counted here."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    u = b - a
    points = []
    for p, q in segments:
        v = q - p
        w = a - p
        uu, uv, vv, uw, vw = u @ u, u @ v, v @ v, u @ w, v @ w
        det = uu * vv - uv * uv
        # A segment along the line meets it at its ends alone.
        if det <= 1e-12 * uu * vv:
            continue
        s, t = (uv * vw - vv * uw) / det, (uu * vw - uv * uw) / det
        slack = tolerance / np.sqrt(vv)
        if 0.0 <= s <= 1.0 and -slack <= t <= 1.0 + slack and np.linalg.norm(a + s * u - p - t * v) <= tolerance:
            points.append(tuple(a + s * u))
    return points


def partial_line_relations(data: dict) -> dict[str, list[str]]:
    """The members that may meet only part of a curve connection's line, by its ref_id: a member crossing the line,
    along a stretch of it, or a surface the line runs past. Such a relation pairs the member's nodes with the line's
    nodes where they meet, a node group of their own; the members related to the line meet all of it together
    (off_members_report). A member taken here that meets the whole line is paired the same way, with the line's
    every node."""
    tolerance = model_tolerance(data)
    lines = {conn["ref_id"]: conn for conn in data["connections"] if conn["geometry_type"] == "Edge"}
    partial = {}
    for member in data["members"]:
        for rel in member["connections"]:
            conn = lines.get(rel["related_connection"])
            if conn is not None and not rel["eccentricity"] and not _meets_whole_line(member, conn, tolerance):
                partial.setdefault(conn["ref_id"], []).append(member["ref_id"])
    return partial


def _meets_whole_line(member: dict, conn: dict, tolerance: float) -> bool:
    """Whether a member reaches every point of a curve connection's line: a curve member both its ends, a surface
    both its ends with no side of its border crossing it between them."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    geometry = np.array(member["geometry"], dtype=float)
    if member["geometry_type"] == "Edge":
        return _point_segment(a, *geometry) <= tolerance and _point_segment(b, *geometry) <= tolerance
    if member["geometry_type"] == "Face":
        if _point_polygon(a, geometry) > tolerance or _point_polygon(b, geometry) > tolerance:
            return False
        return not any(_inside_edge(p, conn, tolerance) for p in _crossings(_edges(geometry), conn, tolerance))
    return False


def _line_crossings(data: dict, tolerance: float) -> list[tuple]:
    """The points where two curve connections of one member cross inside both lines, where the member reaches.
    Neither ends there, yet the member's node there is tied to both, which plan_ties takes as at a point where
    connections end."""
    lines = {conn["ref_id"]: conn for conn in data["connections"] if conn["geometry_type"] == "Edge"}
    points = []
    for member in data["members"]:
        refs = sorted(
            {
                rel["related_connection"]
                for rel in member["connections"]
                if not rel["eccentricity"] and rel["related_connection"] in lines
            }
        )
        for i, one in enumerate(refs):
            for two in refs[i + 1 :]:
                segment = [tuple(np.array(p, dtype=float) for p in lines[two]["geometry"])]
                for point in _crossings(segment, lines[one], tolerance):
                    inside = _inside_edge(point, lines[one], tolerance) and _inside_edge(point, lines[two], tolerance)
                    reached = geometry_distance(point, "Vertex", member["geometry"], member["geometry_type"])
                    if inside and reached <= tolerance:
                        points.append(point)
    return points


def coupling_split_points(data: dict) -> dict[str, list[list[float]]]:
    """The points inside each curve connection's line where the line, and the edges of the members it relates,
    are split before meshing, by curve connection ref_id, in order along the line.

    A member's partition puts a vertex wherever one of its other connections, or a corner of its own, lies on its
    edge, and the edge is meshed piece by piece from those vertices. The connection's line and the other members'
    edges along it are meshed the same way only if they are split at the same points, and their nodes are tied
    pairwise. So each point of a related member that lies inside the line splits the line and every related
    member's edge along it, and so does each point where the member's line, the border of its surface, or the border
    of a surface connection of that member crosses the line. So does every point where another connection ends
    inside the line, or where another line of one of its members crosses it, so that the line has a node there for
    plan_ties to tie once."""
    tolerance = model_tolerance(data)
    connections = {conn["ref_id"]: conn for conn in data["connections"]}
    ends = [p for conn in data["connections"] for p in _end_points(conn)] + _line_crossings(data, tolerance)
    ends = np.array(ends, dtype=float).reshape(-1, 3)
    # Each line's candidates are every connection's end points, then the points of the members it relates.
    candidates = {ref_id: [] for ref_id, conn in connections.items() if conn["geometry_type"] == "Edge"}
    relating = {ref_id: [] for ref_id in candidates}
    for member in data["members"]:
        for rel in member["connections"]:
            if rel["related_connection"] in relating and not rel["eccentricity"]:
                relating[rel["related_connection"]].append(member)
    for ref_id, members in relating.items():
        for member in members:
            geometry = member["geometry"]
            candidates[ref_id].extend(
                tuple(p) for p in ([geometry] if member["geometry_type"] == "Vertex" else geometry)
            )
            # Where the member's line, or the border of its surface, crosses the line.
            if member["geometry_type"] == "Edge":
                member_line = [np.array(p, dtype=float) for p in geometry]
                candidates[ref_id].extend(_crossings([member_line], connections[ref_id], tolerance))
            elif member["geometry_type"] == "Face":
                candidates[ref_id].extend(_border_points(member, connections[ref_id], tolerance))
            for rel in member["connections"]:
                if rel["eccentricity"]:
                    candidates[ref_id].append(tuple(rel["eccentricity"]["point_on_member"]))
                elif connections[rel["related_connection"]]["geometry_type"] == "Face":
                    # The member's partition splits it where a surface connection's border meets the line too.
                    face = connections[rel["related_connection"]]
                    candidates[ref_id].extend(_border_points(face, connections[ref_id], tolerance))
    split = {}
    for ref_id, points in candidates.items():
        conn = connections[ref_id]
        points = np.vstack([ends, np.array(points, dtype=float).reshape(-1, 3)])
        inside = _cluster([tuple(p) for p in _points_inside_edge(points, conn, tolerance)], tolerance)
        if inside:
            a, b = (np.array(p, dtype=float) for p in conn["geometry"])
            inside.sort(key=lambda p: float(np.dot(np.subtract(p, a), b - a)))
            split[ref_id] = [[float(x) for x in p] for p in inside]
    return split


def _points_inside_edge(points: np.ndarray, conn: dict, tolerance: float) -> np.ndarray:
    """The rows of points that _inside_edge accepts for the connection, all at once."""
    if not len(points):
        return points
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    ab = b - a
    length = float(np.linalg.norm(ab))
    t = (points - a) @ ab / float(np.dot(ab, ab))
    inside = (t * length > tolerance) & ((1 - t) * length > tolerance)
    distance = np.linalg.norm(a + t[:, None] * ab - points, axis=1)
    return points[inside & (distance <= tolerance)]


def plan_ties(data: dict) -> list[dict]:
    """Mark the relations to leave out at the points where connections end, or where two lines of one member cross
    (_line_crossings), and return those points.

    A curve connection that such a point lies inside takes part there as one ending there does: its line and the
    edges of its members have a node at the point (coupling_split_points), and its relations there are tied once
    with the others.

    Each returned point is {"name", "coordinates"} for a node group of the nodes at it. An edge relation left
    out at a point lists that group in its row's "sans"; a vertex relation left out has its row's "keep" False.
    Requires the "liaisons" of each connection and relationship (scriptCodeAster.CommandFileConstructor)."""
    tolerance = model_tolerance(data)
    connections = data["connections"]
    end_points = [(i, p) for i, conn in enumerate(connections) for p in _end_points(conn)]
    points = _cluster([p for _, p in end_points] + _line_crossings(data, tolerance), tolerance)
    # The tests of _inside_edge, for every point against every connection's end points and lines at once.
    end_owner = np.array([i for i, _ in end_points], dtype=int)
    ends = np.array([p for _, p in end_points], dtype=float).reshape(-1, 3)
    edges = [i for i, conn in enumerate(connections) if conn["geometry_type"] == "Edge"]
    a = np.array([connections[i]["geometry"][0] for i in edges], dtype=float).reshape(-1, 3)
    ab = np.array([connections[i]["geometry"][1] for i in edges], dtype=float).reshape(-1, 3) - a
    length = np.linalg.norm(ab, axis=1)
    length_squared = np.einsum("ij,ij->i", ab, ab)
    edge_owner = np.array(edges, dtype=int)
    used = []
    for point in points:
        t = np.einsum("ij,ij->i", point - a, ab) / length_squared
        inside = (t * length > tolerance) & ((1 - t) * length > tolerance)
        on_line = np.linalg.norm(a + t[:, None] * ab - point, axis=1) <= tolerance
        at_end = np.linalg.norm(ends - point, axis=1) <= tolerance
        indices = set(end_owner[at_end].tolist()) | set(edge_owner[inside & on_line].tolist())
        here = [connections[i] for i in sorted(indices)]

        dropped = _redundant(_relation_edges(here, _reaches(data, point, tolerance)))
        if dropped:
            name = f"PT_{len(used) + 1}"
            used.append({"name": name, "coordinates": tuple(float(v) for v in point)})
            for liaisons, i, at_vertex in dropped:
                # A vertex relation exists only at its point; an edge relation is left out at this point only.
                if at_vertex:
                    liaisons["keep"][i] = False
                else:
                    liaisons["sans"][i].append(name)

    return used


def _reaches(data: dict, place, tolerance: float):
    """Whether a member, by ref_id, reaches a point: a member that meets only part of a line takes part in the ties
    of the line's points it meets alone."""
    members = {member["ref_id"]: member for member in data["members"]}

    def reaches(ref_id: str) -> bool:
        member = members[ref_id]
        return geometry_distance(place, "Vertex", member["geometry"], member["geometry_type"]) <= tolerance

    return reaches


def _relation_edges(here: list[dict], reaches) -> list[tuple]:
    """The relations of the connections as edges of a graph: (node a, node b, liaisons, row index, at a vertex),
    restraints first. A relation to a line is taken only where its member reaches (_reaches)."""
    edges = []
    for conn in here:
        liaisons = conn["liaisons"]
        for i in range(len(liaisons["names"])):
            edges.append((("conn", conn["ref_id"]), GROUND, liaisons, i, conn["geometry_type"] == "Vertex"))
    for conn in here:
        for rel in conn["related_members"]:
            if rel["eccentricity"]:
                continue
            if conn["geometry_type"] == "Edge" and not reaches(rel["relating_member"]):
                continue
            liaisons = rel["liaisons"]
            for i in range(len(liaisons["names"])):
                member, node = ("member", rel["relating_member"]), ("conn", conn["ref_id"])
                edges.append((member, node, liaisons, i, conn["geometry_type"] == "Vertex"))
    return edges


def _redundant(edges: list[tuple]) -> list[tuple]:
    """The rows that repeat earlier ones, kind by kind: (liaisons, row index, at a vertex).

    Each row ties one kind of motion of node a to node b (or to the ground) along its axis, a linear equation in
    their displacements. A row is left out when the rows kept before it already imply it: when it adds nothing to
    the space they span. Relations on all three axes of the kind are taken first, then the others."""
    dropped = []
    for kind, names in _KINDS.items():
        kind_edges = [e for e in edges if _kind(e[2]["names"][e[3]]) == kind]
        # A relation is whole when its liaisons tie all three axes of the kind.
        whole = [e for e in kind_edges if set(names) <= set(e[2]["names"])]
        partial = [e for e in kind_edges if not set(names) <= set(e[2]["names"])]
        axes = []
        indices = [_axis_index(axes, e[2]["axes"][e[3]]) for e in partial]
        if all(abs(float(np.dot(u, v))) <= _DEPENDENT for j, u in enumerate(axes) for v in axes[:j]):
            dropped.extend(_redundant_by_axis(whole, partial, indices))
        else:
            dropped.extend(_redundant_by_rank(whole + partial))
    return dropped


def _redundant_by_axis(whole: list[tuple], partial: list[tuple], indices: list[int]) -> list[tuple]:
    """The rows left out where the partial rows' axes are at right angles to each other: the equations then part
    by axis, and a spanning forest of the ties along each axis keeps the rows the rank would."""
    dropped = []
    joined, pairs = _UnionFind(), {}
    for a, b, liaisons, i, at_vertex in whole:
        key = (id(liaisons), a, b)
        if key not in pairs:
            pairs[key] = joined.union(a, b)
        if not pairs[key]:
            dropped.append((liaisons, i, at_vertex))
    by_axis = {}
    for (a, b, liaisons, i, at_vertex), axis in zip(partial, indices):
        if axis not in by_axis:
            by_axis[axis] = _UnionFind()
            for edge in whole:
                by_axis[axis].union(edge[0], edge[1])
        if not by_axis[axis].union(a, b):
            dropped.append((liaisons, i, at_vertex))
    return dropped


def line_stretches(data: dict) -> list[dict]:
    """The stretches of line where two curve connections or more overlap, between consecutive points where any of
    them ends or is split (coupling_split_points), each {"name", "connections", "a", "b", "tolerance"}: the
    connections' ref_ids and the stretch's ends. Their relations may close a loop along the whole stretch, such
    as two walls tied to each other and each to the same slab; plan_line_ties ties them once there, on the nodes
    strictly inside the stretch, which the Salome script groups under the stretch's name. The points between
    stretches are tied by plan_ties."""
    tolerance = model_tolerance(data)
    split = coupling_split_points(data)
    edges = sorted(
        (conn for conn in data["connections"] if conn["geometry_type"] == "Edge"), key=lambda conn: conn["ref_id"]
    )
    lines = []  # (a, unit direction, connections)
    # Each line's point and direction, for testing a connection against every line found so far at once.
    origins, directions = np.empty((len(edges), 3)), np.empty((len(edges), 3))
    for conn in edges:
        a, b = (np.array(p, dtype=float) for p in conn["geometry"])
        u = (b - a) / np.linalg.norm(b - a)
        la, lu = origins[: len(lines)], directions[: len(lines)]
        on_line = np.abs(np.abs(lu @ u) - 1.0) <= 1e-9
        for p in (a, b):
            offset = p - la
            on_line &= np.linalg.norm(offset - np.einsum("ij,ij->i", offset, lu)[:, None] * lu, axis=1) <= tolerance
        found = np.flatnonzero(on_line)
        if len(found):
            lines[found[0]][2].append(conn)
        else:
            origins[len(lines)], directions[len(lines)] = a, u
            lines.append((a, u, [conn]))
    stretches = []
    for origin, u, members in lines:
        if len(members) < 2:
            continue

        def along(p):
            return float(np.dot(np.subtract(p, origin), u))

        spans = [(conn, *sorted(along(p) for p in conn["geometry"])) for conn in members]
        cuts = sorted({along(p) for conn in members for p in conn["geometry"] + split.get(conn["ref_id"], [])})
        distinct = [cuts[0]]
        for t in cuts[1:]:
            if t - distinct[-1] > tolerance:
                distinct.append(t)
        for lo, hi in zip(distinct, distinct[1:]):
            here = [conn["ref_id"] for conn, a, b in spans if a <= lo + tolerance and b >= hi - tolerance]
            if len(here) >= 2:
                stretches.append(
                    {
                        "name": f"ST_{len(stretches) + 1}",
                        "connections": here,
                        "a": [float(x) for x in origin + lo * u],
                        "b": [float(x) for x in origin + hi * u],
                        "tolerance": tolerance,
                    }
                )
    return stretches


def plan_line_ties(data: dict, stretches: list[dict]) -> None:
    """Leave out, along each stretch, the relations that repeat others there: an edge relation left out lists the
    stretch's group in its row's "sans". The command file leaves them out where its mesh has the stretch's node
    group (runtime.line_tie_occurrences). Requires the "liaisons" of each connection and relationship, and runs after
    plan_ties. A member that meets part of a line meets a stretch whole or not at all, as the line is split where
    the member's points lie on it (coupling_split_points), so it takes part where it reaches the stretch's middle."""
    connections = {conn["ref_id"]: conn for conn in data["connections"]}
    tolerance = model_tolerance(data)
    for stretch in stretches:
        here = [connections[ref] for ref in stretch["connections"]]
        middle = (np.array(stretch["a"]) + np.array(stretch["b"])) / 2
        for liaisons, i, _ in _redundant(_relation_edges(here, _reaches(data, middle, tolerance))):
            liaisons["sans"][i].append(stretch["name"])


def held_on_face(support_axes: list, relation_axes: list) -> list[tuple]:
    """The directions in which a surface support holds the nodes of a member inside it: those that both the support
    and the relationship hold rigidly. The member is tied to the support along the relationship's directions and
    the support to the ground along its own, so its nodes are held along the directions common to both. The
    support has no mesh of its own (the Salome script): the nodes of a mesh of its face would not match the
    member's."""
    return _complement(_complement(support_axes) + _complement(relation_axes))
