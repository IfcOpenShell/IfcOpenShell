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

from .errors import message_name
from .geometry import (
    border_points,
    distinct_points,
    end_points,
    face_point_off,
    geometry_distance,
    inside_line,
    line_stretches_met,
    meets_whole_line,
    point_distance,
    points_inside_line,
    polygon_plane,
    rings,
    segment_crossings,
)
from .load_transfer import reach
from .loads import FORCES, MOMENTS
from .runtime import DEPENDENT as _DEPENDENT
from .runtime import GROUND
from .runtime import redundant_by_rank as _redundant_by_rank

logger = logging.getLogger(__name__)

DOF_NAMES = ("dx", "dy", "dz", "drx", "dry", "drz")
_KINDS = {"T": ("dx", "dy", "dz"), "R": ("drx", "dry", "drz")}

# A load's component along a direction is load where it exceeds this share of the load's own size.
_LOAD_SHARE = 1e-9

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
        for kind, axis in _reaching(conn, written_springs):
            reached[kind].append(axis)
        conn["free_directions"] = [
            (_dofs(_KINDS[kind][0]), direction) for kind in ("T", "R") for direction in _complement(reached[kind])
        ]


def _reaching(conn: dict, written_springs) -> list[tuple]:
    """(kind, axis) of each row and spring that reaches a connection's nodes, in order: its own restraint and
    springs, then the rows of each relation to it, and the springs of those whose springs are written."""
    reaching = _rows_and_springs(conn, True)
    for rel in conn["related_members"]:
        if rel["eccentricity"]:
            # Unified with the connection node on all six degrees of freedom.
            reaching += [(kind, axis) for kind in ("T", "R") for axis in np.eye(3).tolist()]
        else:
            reaching += _rows_and_springs(rel, written_springs(rel))
    return reaching


def _rows_and_springs(item: dict, springs: bool) -> list[tuple]:
    """(kind, axis) of each row of a connection's or relationship's liaisons, then, with springs, of each of its
    degrees of freedom a spring holds."""
    found = [(_kind(name), axis) for name, axis in zip(item["liaisons"]["names"], item["liaisons"]["axes"])]
    if springs:
        stiffnesses = enumerate(item["stiffnesses"])
        found += [(_kind(DOF_NAMES[i]), item["orientation"][i % 3]) for i, stiffness in stiffnesses if stiffness]
    return found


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


def loaded_free_directions(data: dict) -> list[str]:
    """One line per direction of a connection that no relation, restraint or spring reaches (find_free_directions)
    and that a load acts along, naming the connection, the direction and the load cases. The model gives such a
    load no path: restrained, the direction would take it as a reaction and no member would carry it. Empty if no
    load acts along one."""
    names = [case.get("Name") or f"#{case['id']}" for case in data.get("load_cases", [])]
    lines = []
    for conn in data["connections"]:
        every = [(conn.get("loads") or {}).get("loadsLC"), *(load["loads"] for load in conn.get("line_loads", []))]
        for dofs, direction in conn.get("free_directions") or []:
            translation = tuple(dofs) == ("DX", "DY", "DZ")
            loaded = np.zeros(len(names), dtype=bool)
            for loads in filter(None, every):
                keys = FORCES if translation else MOMENTS
                vectors = np.array([loads.get(key, np.zeros(len(names))) for key in keys])
                along = np.abs(np.asarray(direction, dtype=float) @ vectors)
                loaded |= along > _LOAD_SHARE * np.linalg.norm(vectors, axis=0)
            cases = [name for name, is_loaded in zip(names, loaded) if is_loaded]
            if cases:
                kind = "translation along" if translation else "rotation about"
                where = message_name(conn["ref_id"], conn.get("Name"))
                lines.append(f"{where}: {kind} {_direction_name(direction)}, loaded in {', '.join(cases)}")
    return lines


def relation_gaps(data: dict) -> list[dict]:
    """The relationships that join a member to a connection its topology does not reach, farther apart than the
    model's tolerance: a member drawn short of its connection, or beside it. An IfcRelConnectsWithEccentricity
    states such an offset: to a point connection, the point it gives on the member is held to lie there. A
    load-transfer panel reaches as far as its drawing may slip (load_transfer.reach). Each gap is a dict of the
    relationship, the member and the connection (ref_id and Name), whether it is eccentric, and the distance of the
    member from the connection or the eccentric point, in the model's length unit."""
    tolerance = model_tolerance(data)
    connections = {conn["ref_id"]: conn for conn in data["connections"]}
    panels = data.get("panels", [])
    gaps = []
    for member in data["members"] + panels:
        nearest = reach(member, tolerance) if member in panels else tolerance
        for rel in member["connections"]:
            if rel["related_connection"] not in connections:
                continue
            conn = connections[rel["related_connection"]]
            eccentric = bool(rel["eccentricity"])
            if eccentric and conn["geometry_type"] != "Vertex":
                continue
            reached = {**conn, "geometry": rel["eccentricity"]["point_on_member"]} if eccentric else conn
            distance = geometry_distance(reached, member)
            if distance > nearest:
                gaps.append(
                    {
                        "relation": rel["ref_id"],
                        "member": member["ref_id"],
                        "member_name": member.get("Name"),
                        "connection": conn["ref_id"],
                        "connection_name": conn.get("Name"),
                        "eccentric": eccentric,
                        "distance": distance,
                    }
                )
    return gaps


def gaps_report(data: dict) -> list[str]:
    """One line per relation_gaps entry, naming the member, the connection and the relationship, and what to
    change, with the distance in the file's length unit. Empty if there is none."""
    unit = data.get("length_unit") or {"symbol": "m", "metres": 1.0}
    lines = []
    for gap in relation_gaps(data):
        member = f"{gap['member'].replace('|', ' #')} '{gap['member_name'] or ''}'"
        connection = f"{gap['connection'].replace('|', ' #')} '{gap['connection_name'] or ''}'"
        relation = gap["relation"].replace("|", " #")
        distance = f"{gap['distance'] / unit['metres']:.6g} {unit['symbol']}"
        if gap["eccentric"]:
            lines.append(
                f"{member} is {distance} from the point where {relation} joins it to {connection}. Give its "
                "PointOnRelatingElement on the member, in the member's local axes."
            )
        else:
            lines.append(
                f"{member} is {distance} from {connection}, which {relation} relates it to. Join them where they "
                "meet, or relate them with an IfcRelConnectsWithEccentricity."
            )
    return lines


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
            normal, origin = polygon_plane(rings(conn))
            surfaces = [
                member
                for _, member in rels
                if member["geometry_type"] == "Face"
                and all(abs(float((np.array(p) - origin) @ normal)) <= tolerance for p in member["geometry"])
            ]
            point = face_point_off(conn, surfaces, tolerance) if surfaces else None
            if point is not None:
                lines.append(f"{where}: its point {place(point)} lies on none of the surfaces related to it")
    return lines


def check_gaps(data: dict, check_connections: bool = True) -> None:
    """Raise FreeConnectionsError naming the relationships that join a member to a connection its topology does not
    reach (gaps_report), the connections that lie partly off their members (off_members_report), and the loads
    along directions nothing reaches, once find_free_directions has found them (loaded_free_directions); with
    check_connections False, log them as a warning."""
    gaps, off, loaded = gaps_report(data), off_members_report(data), loaded_free_directions(data)
    if not gaps and not off and not loaded:
        return
    lines = []
    if loaded:
        lines += [
            f"{len(loaded)} load(s) act along a direction of a connection that no member, restraint or spring "
            "reaches, so nothing in the model can carry them. Make a relationship to the connection hold that "
            "direction, restrain the connection or give it a spring there, or remove the load:",
            *loaded,
        ]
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


def spring_stiffnesses(condition) -> tuple[float, ...]:
    """The stiffness of each degree of freedom (DOF_NAMES) that a condition holds with a spring, zero for the others. It
    may be negative, for a spring that pushes on the way the joint moves, as IFC4 allows."""
    values = [(condition or {}).get(name) for name in DOF_NAMES]
    return tuple(v if isinstance(v, float) else 0.0 for v in values)


def has_springs(condition) -> bool:
    """Whether a condition holds any degree of freedom with a spring."""
    return any(spring_stiffnesses(condition))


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
        if any(conn["stiffnesses"]):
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
            if conn is not None and not rel["eccentricity"] and not meets_whole_line(member, conn, tolerance):
                partial.setdefault(conn["ref_id"], []).append(member["ref_id"])
    return partial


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
                points += _crossings_reached(member, lines[one], lines[two], tolerance)
    return points


def _crossings_reached(member: dict, one: dict, two: dict, tolerance: float) -> list[tuple]:
    """The points where the lines of curve connections one and two cross inside both, where the member reaches."""
    segment = [tuple(np.array(p, dtype=float) for p in two["geometry"])]
    points = []
    for point in segment_crossings(segment, one, tolerance):
        inside = inside_line(point, one, tolerance) and inside_line(point, two, tolerance)
        if inside and point_distance(point, member) <= tolerance:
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
    ends = [p for conn in data["connections"] for p in end_points(conn)] + _line_crossings(data, tolerance)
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
            candidates[ref_id] += _member_split_points(member, connections[ref_id], connections, tolerance)
    split = {}
    for ref_id, points in candidates.items():
        conn = connections[ref_id]
        points = np.vstack([ends, np.array(points, dtype=float).reshape(-1, 3)])
        inside = distinct_points([tuple(p) for p in points_inside_line(points, conn, tolerance)], tolerance)
        if inside:
            a, b = (np.array(p, dtype=float) for p in conn["geometry"])
            inside.sort(key=lambda p: float(np.dot(np.subtract(p, a), b - a)))
            split[ref_id] = [[float(x) for x in p] for p in inside]
    return split


def _member_split_points(member: dict, line: dict, connections: dict, tolerance: float) -> list[tuple]:
    """The points of a member related to a curve connection that may split the connection's line
    (coupling_split_points): the member's own points, where its line or the border of its surface crosses the line,
    the member's ends of its eccentric relations, and where the border of a surface connection of the member crosses
    the line. connections: every connection, by ref_id."""
    geometry = member["geometry"]
    points = [tuple(p) for p in ([geometry] if member["geometry_type"] == "Vertex" else geometry)]
    if member["geometry_type"] == "Edge":
        points += segment_crossings([[np.array(p, dtype=float) for p in geometry]], line, tolerance)
    elif member["geometry_type"] == "Face":
        points += border_points(member, line, tolerance)
    for rel in member["connections"]:
        if rel["eccentricity"]:
            points.append(tuple(rel["eccentricity"]["point_on_member"]))
        elif connections[rel["related_connection"]]["geometry_type"] == "Face":
            # The member's partition splits it where a surface connection's border meets the line too.
            points += border_points(connections[rel["related_connection"]], line, tolerance)
    return points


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
    owned_ends = [(i, p) for i, conn in enumerate(connections) for p in end_points(conn)]
    points = distinct_points([p for _, p in owned_ends] + _line_crossings(data, tolerance), tolerance)
    # The tests of inside_line, for every point against every connection's end points and lines at once.
    end_owner = np.array([i for i, _ in owned_ends], dtype=int)
    ends = np.array([p for _, p in owned_ends], dtype=float).reshape(-1, 3)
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
        return point_distance(place, members[ref_id]) <= tolerance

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
