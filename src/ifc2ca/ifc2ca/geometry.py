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

"""The geometry of the model's topology that the relations need: distances between points, segments and planar
polygons, and where a curve connection's line meets the members and the other lines. A point is its three
coordinates, a segment its two ends, a polygon its rings, the corners of its outline in order and then those of each of
its openings, and a curve connection's line the segment of its "geometry"."""

from __future__ import annotations

import numpy as np


def point_segment_distance(p, a, b) -> float:
    """The shortest distance between point p and segment ab."""
    ab = b - a
    denominator = float(ab @ ab)
    t = 0.0 if denominator == 0.0 else min(1.0, max(0.0, float((p - a) @ ab) / denominator))
    return float(np.linalg.norm(p - (a + t * ab)))


def segment_segment_distance(a, b, c, d) -> float:
    """The shortest distance between segments ab and cd."""
    u, v, w = b - a, d - c, a - c
    uu, uv, vv, uw, vw = float(u @ u), float(u @ v), float(v @ v), float(u @ w), float(v @ w)
    denominator = uu * vv - uv * uv
    ends = (
        point_segment_distance(a, c, d),
        point_segment_distance(b, c, d),
        point_segment_distance(c, a, b),
        point_segment_distance(d, a, b),
    )
    if uu == 0.0 or vv == 0.0 or denominator <= 1e-12 * uu * vv:
        # A point, or parallel segments: the nearest pair includes an end of one of them.
        return min(ends)
    s = min(1.0, max(0.0, (uv * vw - vv * uw) / denominator))
    t = min(1.0, max(0.0, (uu * vw - uv * uw) / denominator))
    distance = float(np.linalg.norm(a + s * u - (c + t * v)))
    return min(distance, *ends)


def rings(item: dict) -> list[np.ndarray]:
    """The polygon of an item whose topology is a face: its outline ("geometry") and its openings ("openings")."""
    return [np.array(ring, dtype=float) for ring in (item["geometry"], *item.get("openings", ()))]


def _area_vector(ring):
    """The area of a planar ring of corners along its normal (Newell's method). The products are taken from its first
    corner, as from a far origin they would lose the normal to rounding."""
    corners = np.asarray(ring, dtype=float) - ring[0]
    return np.cross(corners, np.roll(corners, -1, axis=0)).sum(axis=0) / 2


def ring_area(ring) -> float:
    """The area inside a planar ring of corners."""
    return float(np.linalg.norm(_area_vector(ring)))


def polygon_plane(polygon):
    """A planar polygon's unit normal, by the order of its outline's corners, and a point of it."""
    area = _area_vector(polygon[0])
    return area / np.linalg.norm(area), polygon[0][0]


def polygon_area(polygon) -> tuple[float, np.ndarray, np.ndarray]:
    """The area of a planar polygon, its openings left out, its unit normal and its centroid."""
    normal, origin = polygon_plane(polygon)
    area, moment = 0.0, np.zeros(3)
    for k, ring in enumerate(polygon):
        corners = np.asarray(ring, dtype=float) - origin
        fan = [(a - corners[0], b - corners[0]) for a, b in zip(corners[1:-1], corners[2:])]
        pieces = np.array([float(np.cross(a, b) @ normal) / 2 for a, b in fan])
        # An opening's corners may run either way round.
        pieces *= np.sign(pieces.sum()) * (1 if k == 0 else -1)
        area += float(pieces.sum())
        moment += sum(piece * (corners[0] + (a + b) / 3) for piece, (a, b) in zip(pieces, fan))
    return area, normal, origin + moment / area


def inside_polygon(point, polygon, normal) -> bool:
    """Whether a point of the polygon's plane lies inside it: crossings along a ray in the plane's projection, which
    for a point in an opening are even in number, as for one outside."""
    drop = int(np.argmax(np.abs(normal)))
    keep = [i for i in range(3) if i != drop]
    x, y = point[keep]
    inside = False
    for p, q in ((p[keep], q[keep]) for p, q in polygon_edges(polygon)):
        if (p[1] > y) != (q[1] > y) and x < p[0] + (y - p[1]) * (q[0] - p[0]) / (q[1] - p[1]):
            inside = not inside
    return inside


def polygon_edges(polygon):
    """The sides of a polygon, those of its openings too, each the pair of its ends."""
    return [side for ring in polygon for side in zip(ring, np.roll(ring, -1, axis=0))]


def point_polygon_distance(p, polygon) -> float:
    """The shortest distance between point p and a planar polygon, its inside included: also where the rounding of its
    corners leaves a side off the plane of the others."""
    normal, origin = polygon_plane(polygon)
    height = float((p - origin) @ normal)
    inside = [abs(height)] if inside_polygon(p - height * normal, polygon, normal) else []
    return min([*inside, *(point_segment_distance(p, a, b) for a, b in polygon_edges(polygon))])


def drawn_on_polygon(p, polygon, slip: float):
    """A point meant to lie on a planar polygon, moved onto it from no farther than the slip, by which the coordinates
    of a file may be rounded: to a corner that near, else to a side, else straight onto its plane. As it is from
    farther."""
    corners = np.vstack(polygon)
    distances = np.linalg.norm(corners - p, axis=1)
    if distances.min() <= slip:
        return corners[int(np.argmin(distances))]
    a, b = (np.array(ends) for ends in zip(*polygon_edges(polygon)))
    ab = b - a
    t = np.clip(((p - a) * ab).sum(axis=1) / (ab**2).sum(axis=1), 0.0, 1.0)
    feet = a + t[:, None] * ab
    distances = np.linalg.norm(feet - p, axis=1)
    if distances.min() <= slip:
        return feet[int(np.argmin(distances))]
    normal, origin = polygon_plane(polygon)
    height = float((p - origin) @ normal)
    return p - height * normal if abs(height) <= slip else p


def segment_polygon_distance(a, b, polygon) -> float:
    """The shortest distance between segment ab and a planar polygon, its inside included."""
    normal, origin = polygon_plane(polygon)
    ha, hb = float((a - origin) @ normal), float((b - origin) @ normal)
    if ha * hb <= 0.0 and ha != hb:
        crossing = a + (b - a) * ha / (ha - hb)
        if inside_polygon(crossing, polygon, normal):
            return 0.0
    return min(
        point_polygon_distance(a, polygon),
        point_polygon_distance(b, polygon),
        *(segment_segment_distance(a, b, c, d) for c, d in polygon_edges(polygon)),
    )


def point_distance(point, item: dict) -> float:
    """The shortest distance between a point and an item's topology (geometry_distance)."""
    return geometry_distance({"geometry": point, "geometry_type": "Vertex"}, item)


def geometry_distance(one: dict, two: dict) -> float:
    """The shortest distance between two items' topology: a Vertex (a point), an Edge (a segment) or a Face (a
    planar polygon), as parsed."""
    type_a, type_b = one["geometry_type"], two["geometry_type"]
    if type_a == "Face" and type_b != "Face" or type_b == "Vertex" and type_a != "Vertex":
        return geometry_distance(two, one)
    a, b = (
        rings(item) if item["geometry_type"] == "Face" else np.asarray(item["geometry"], dtype=float)
        for item in (one, two)
    )
    if type_a == "Vertex":
        if type_b == "Vertex":
            return float(np.linalg.norm(a - b))
        return point_segment_distance(a, *b) if type_b == "Edge" else point_polygon_distance(a, b)
    if type_a == "Edge":
        return segment_segment_distance(*a, *b) if type_b == "Edge" else segment_polygon_distance(*a, b)
    return min(
        *(segment_polygon_distance(p, q, b) for p, q in polygon_edges(a)),
        *(segment_polygon_distance(p, q, a) for p, q in polygon_edges(b)),
    )


def end_points(conn: dict) -> list:
    """The points where a point or curve connection ends: its point, or both ends of its line; none for a surface."""
    if conn["geometry_type"] == "Vertex":
        return [tuple(conn["geometry"])]
    if conn["geometry_type"] == "Edge":
        return [tuple(conn["geometry"][0]), tuple(conn["geometry"][1])]
    return []


def distinct_points(points: list[tuple], tolerance: float) -> list[tuple]:
    """Distinct points among the given ones, in order of first appearance."""
    distinct = []
    kept = np.empty((len(points), 3))
    for point in points:
        if not (np.linalg.norm(kept[: len(distinct)] - point, axis=1) <= tolerance).any():
            kept[len(distinct)] = point
            distinct.append(point)
    return distinct


def inside_line(point, conn: dict, tolerance: float) -> bool:
    """Whether a point lies on a curve connection's line, farther than the tolerance from both its ends."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    ab = b - a
    t = float(np.dot(np.subtract(point, a), ab) / np.dot(ab, ab))
    if t * np.linalg.norm(ab) <= tolerance or (1 - t) * np.linalg.norm(ab) <= tolerance:
        return False
    return np.linalg.norm(a + t * ab - point) <= tolerance


def points_inside_line(points: np.ndarray, conn: dict, tolerance: float) -> np.ndarray:
    """The rows of points that inside_line accepts for the connection, all at once."""
    if not len(points):
        return points
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    ab = b - a
    length = float(np.linalg.norm(ab))
    t = (points - a) @ ab / float(np.dot(ab, ab))
    inside = (t * length > tolerance) & ((1 - t) * length > tolerance)
    distance = np.linalg.norm(a + t[:, None] * ab - points, axis=1)
    return points[inside & (distance <= tolerance)]


def border_points(face: dict, conn: dict, tolerance: float) -> list[tuple]:
    """The points of a surface's border, around its openings too, that may lie on a curve connection's line: its
    corners, and the points of the line where a side of the border crosses it."""
    polygon = rings(face)
    return [tuple(p) for ring in polygon for p in ring] + segment_crossings(polygon_edges(polygon), conn, tolerance)


def segment_crossings(segments: list, conn: dict, tolerance: float) -> list[tuple]:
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


def meets_whole_line(member: dict, conn: dict, tolerance: float) -> bool:
    """Whether a member reaches every point of a curve connection's line: a curve member both its ends, a surface
    both its ends with no side of its border crossing it between them."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    if member["geometry_type"] == "Edge":
        geometry = np.array(member["geometry"], dtype=float)
        return point_segment_distance(a, *geometry) <= tolerance and point_segment_distance(b, *geometry) <= tolerance
    if member["geometry_type"] == "Face":
        polygon = rings(member)
        if point_polygon_distance(a, polygon) > tolerance or point_polygon_distance(b, polygon) > tolerance:
            return False
        crossings = segment_crossings(polygon_edges(polygon), conn, tolerance)
        return not any(inside_line(p, conn, tolerance) for p in crossings)
    return False


def line_stretches_met(member: dict, conn: dict, tolerance: float) -> list[tuple[float, float]]:
    """The stretches of a curve connection's line that a member lies on, as (start, end) distances along the line
    from its first point: a curve member along the line, or a surface whose plane holds the line, inside it or on
    its border, and not across its openings. A member across the line meets it at a point, no stretch."""
    a, b = (np.array(p, dtype=float) for p in conn["geometry"])
    length = float(np.linalg.norm(b - a))
    u = (b - a) / length

    def along(p) -> float:
        return min(length, max(0.0, float((p - a) @ u)))

    def off_line(p) -> float:
        return float(np.linalg.norm(p - a - ((p - a) @ u) * u))

    if member["geometry_type"] == "Edge":
        geometry = np.array(member["geometry"], dtype=float)
        start, end = sorted(along(p) for p in geometry)
        on_line = all(off_line(p) <= tolerance for p in geometry)
        return [(start, end)] if on_line and end - start > tolerance else []
    if member["geometry_type"] != "Face":
        return []
    polygon = rings(member)
    normal, _ = polygon_plane(polygon)
    # Inside the plane, the line goes in or out of the surface only where its border crosses or touches it.
    cuts = [along(p) for ring in polygon for p in ring if off_line(p) <= tolerance]
    cuts += [along(np.array(p)) for p in segment_crossings(polygon_edges(polygon), conn, tolerance)]
    cuts = sorted({0.0, length, *cuts})
    across = 4 * tolerance * np.cross(normal, u)

    def on_surface(start: float, end: float) -> bool:
        """Whether a stretch lies on the surface, which does not cross it between its cuts: its ends and its middle do,
        and the surface is on one side of it at least. Along a side that the outline shares with an opening, as at the
        foot of a door, it is on neither."""
        places = [a + t * u for t in (start, (start + end) / 2, end)]
        beside = any(inside_polygon(places[1] + way * across, polygon, normal) for way in (1, -1))
        return beside and all(point_polygon_distance(p, polygon) <= tolerance for p in places)

    met = []
    for start, end in zip(cuts, cuts[1:]):
        if end - start > tolerance and on_surface(start, end):
            if met and met[-1][1] >= start - tolerance:
                start = met.pop()[0]
            met.append((start, end))
    return met


def face_point_off(conn: dict, surfaces: list, tolerance: float):
    """A point of a surface connection that lies on none of the given surfaces of its plane (items), or None. It may
    lie in an opening of one, where it holds nothing, as a ground support drawn under the whole of a raft does.

    In the connection's plane, the polygons' edges part it into strips, between the abscissae of their corners and
    of the points where two edges cross, and each strip into pieces, between the edges across the strip. No edge
    goes through a piece, so a piece lies on a surface wholly or not at all, and its middle tells which."""
    polygon, others = rings(conn), [rings(surface)[:1] for surface in surfaces]
    normal, origin = polygon_plane(polygon)
    x_axis = (polygon[0][1] - origin) / np.linalg.norm(polygon[0][1] - origin)
    y_axis = np.cross(normal, x_axis)
    edges = [
        (
            np.array([(p - origin) @ x_axis, (p - origin) @ y_axis]),
            np.array([(q - origin) @ x_axis, (q - origin) @ y_axis]),
        )
        for shape in [polygon, *others]
        for p, q in polygon_edges(shape)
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
            if y1 - y0 > tolerance and inside_polygon(point, polygon, normal):
                if all(point_polygon_distance(point, other) > tolerance for other in others):
                    return point
    return None
