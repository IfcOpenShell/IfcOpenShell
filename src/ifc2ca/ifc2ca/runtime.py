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

"""Work the command file does itself, on the mesh Code_Aster reads, where it would otherwise depend on the mesh it
was written from, so that one command file runs on any mesh of its model. The command file carries this module's
source (scriptCodeAster), so it uses numpy alone.

The groups the work needs are returned as DEFI_GROUP occurrences, for the command file to make them all in one call:
each call that adds groups to a mesh takes about as long as making all its groups again, seconds on a mesh with
thousands of them, so that a call per group would take minutes. DEFI_GROUP takes no list of nodes or cells: a group
is made of those at given positions in a group the mesh has (picked), or of the nodes near a point (point_groups).
A pick reads only its group, where a search by place reads the whole mesh for each group."""

import numpy as np

# The ground, at the other end of a row that holds a node alone.
GROUND = ("ground",)

# A row is implied by the rows kept before it when less than this fraction of it lies outside their span: two
# ties along axes about 1e-4 radians apart are one.
DEPENDENT = 1e-4


def point_dimension(points):
    """The number of coordinates Code_Aster takes for a point on the mesh: two when every node lies at one z,
    exactly, as it then takes the mesh as plane, else three. A node a hair off that z makes the mesh
    three-dimensional to it.

    points: the coordinates of the mesh's nodes, three for each, as Code_Aster gives them."""
    zs = np.asarray(points, dtype=float)[:, 2]
    return 2 if (zs == zs[0]).all() else 3


def picked(name, keyword, group, positions):
    """The occurrences making a group of the cells (keyword GROUP_MA) or the nodes (GROUP_NO) at the given positions
    in a group, counted from 1 in the order the mesh lists the group (NUME_INIT, NUME_FIN): a group of each run of
    consecutive positions, and their union when there are several."""
    runs = []
    for position in sorted(positions):
        if runs and position == runs[-1][1] + 1:
            runs[-1][1] = position
        else:
            runs.append([position, position])
    if len(runs) == 1:
        return [{"NOM": name, keyword: group, "NUME_INIT": runs[0][0], "NUME_FIN": runs[0][1]}]
    parts = [
        {"NOM": f"{name}_{k}", keyword: group, "NUME_INIT": first, "NUME_FIN": last}
        for k, (first, last) in enumerate(runs, start=1)
    ]
    return parts + [{"NOM": name, "UNION": tuple(part["NOM"] for part in parts)}]


def point_groups(points, places, dimension, tolerance):
    """The node group at each place: the nodes within twice the tolerance of it, as a sphere's envelope of radius and
    precision the tolerance takes them (DEFI_GROUP, ENV_SPHERE). Returns ({name: nodes}, the CREA_GROUP_NO occurrences
    making them); a place without a node gets no group.

    points: the coordinates of the mesh's nodes, numbered from 0; places: (name, coordinates) of each group;
    dimension: point_dimension."""
    points = np.asarray(points, dtype=float)
    reach = 2 * tolerance
    # The nodes in order of x, so that each place measures its distance to those within reach along x alone.
    order = np.argsort(points[:, 0], kind="stable")
    xs = points[order, 0]
    found, occurrences = {}, []
    for name, place in places:
        place = np.asarray(place, dtype=float)
        start, end = np.searchsorted(xs, place[0] - reach, "left"), np.searchsorted(xs, place[0] + reach, "right")
        candidates = order[start:end]
        near = candidates[np.linalg.norm(points[candidates] - place, axis=1) <= reach]
        if near.size:
            found[name] = sorted(int(node) for node in near)
            occurrences.append(
                {
                    "NOM": name,
                    "OPTION": "ENV_SPHERE",
                    "POINT": tuple(float(v) for v in place[:dimension]),
                    "RAYON": tolerance,
                    "PRECISION": tolerance,
                }
            )
    return found, occurrences


def group_nodes(mesh, made):
    """nodes_of for the planners below: the nodes of a group at a point (point_groups), else of the mesh's group,
    none when the mesh has no such group."""

    def nodes_of(name):
        if name in made:
            return made[name]
        return mesh.getNodes(name) if mesh.hasGroupOfNodes(name) else []

    return nodes_of


def _node_sets(nodes_of):
    """nodes(name) for the planners below: the nodes of a node group as a set, read once from nodes_of."""
    found = {}

    def nodes(name):
        if name not in found:
            found[name] = {int(node) for node in nodes_of(name)}
        return found[name]

    return nodes


def group_of_nodes(nodes_of, name, nodes, within):
    """The CREA_GROUP_NO occurrences making a group of the given nodes of the group `within`, picked by their
    positions in it (picked)."""
    position = {int(node): k for k, node in enumerate(nodes_of(within), start=1)}
    return picked(name, "GROUP_NO", within, [position[node] for node in nodes])


def tie_occurrence(groups1, groups2, equation, sans=()):
    """The LIAISON_GROUP occurrence, as a keyword dictionary, of one equation over node pairs, c1 . D(node 1) +
    c2 . D(node 2) = 0, pairing the nodes of groups1 with those of groups2, less the nodes of the groups `sans`.
    equation: {"DDL_1", "COEF_MULT_1", "DDL_2", "COEF_MULT_2"}, the degrees of freedom and coefficients of each
    side."""
    occurrence = {"GROUP_NO_1": tuple(groups1), "GROUP_NO_2": tuple(groups2)}
    if sans:
        occurrence["SANS_GROUP_NO"] = tuple(sans)
    occurrence.update({key: tuple(equation[key]) for key in ("DDL_1", "DDL_2", "COEF_MULT_1", "COEF_MULT_2")})
    occurrence["COEF_IMPO"] = 0.0
    return occurrence


def line_tie_occurrences(ties, nodes_of):
    """The LIAISON_GROUP occurrences, as keyword dictionaries, of the tie rows left out at some nodes.

    Each tie is {"pairs": [(group 1, group 2, groups left out)], "DDL_1", "COEF_MULT_1", "DDL_2", "COEF_MULT_2"}:
    rows of one equation, which LIAISON_GROUP pairs node to node. A row is left out at the nodes of those of its
    groups left out that the mesh has: the mesh has no node group for a stretch of a line where it has no node,
    and such a stretch leaves out nothing. A row whose nodes, those of its group 2, are all left out holds no
    node, which Code_Aster refuses: it is not written, nor a tie whose rows are all so. A row whose group 2 the
    mesh lacks is written, for Code_Aster to name the group.

    nodes_of(name): the nodes of a node group, none when the mesh has no such group."""
    nodes = _node_sets(nodes_of)
    occurrences = []
    for tie in ties:
        groups1, groups2, sans = [], [], set()
        for group1, group2, left_out in tie["pairs"]:
            present = [name for name in left_out if nodes(name)]
            if nodes(group2) and nodes(group2) <= set().union(*(nodes(name) for name in present)):
                continue
            groups1.append(group1)
            groups2.append(group2)
            sans.update(present)
        if groups1:
            occurrences.append(tie_occurrence(groups1, groups2, tie, sorted(sans)))
    return occurrences


def line_spring_occurrences(points, connectivity, cells_of, springs):
    """The DISCRET occurrences, as keyword dictionaries, of the springs along curve connections, and the
    CREA_GROUP_MA occurrences making the cell groups they need.

    A stiffness by length acts at each node of the line times the length the node stands for: half the length of
    each segment of the line that it ends. Each spring is {"cells": the group of its cells, a point cell at each
    node of the line or a zero-length segment from it to a member's node, "line": the group of the line's
    segments, "CARA", "VALE": the six stiffnesses by length}, and, for a member that meets part of the line,
    "stretches": the (start, end) points of the stretches it lies on, outside which a segment counts for none of
    its nodes. The line is split at their ends, so a segment lies inside a stretch or outside all of them. A
    member that only crosses the line lies on no stretch, and its spring there is zero. The cells whose nodes stand for one length, to a
    billionth of the longest, share an occurrence. Where a group's cells stand for several, each length but the
    most common, usually that of the ends, gets a group of its cells, picked by their positions in the group, and
    the most common length the group's other cells. The segments must have two nodes: in a quadratic mesh a middle
    node's share of a segment is not half of it.

    points: the coordinates of the mesh's nodes, numbered from 0; connectivity: the nodes of each cell, numbered
    from 0; cells_of(name): the cells of a cell group, in the order the mesh lists them."""
    points = np.asarray(points, dtype=float)
    occurrences, groups, made = [], [], 0
    for spring in springs:
        line_nodes, lengths = _node_lengths(points, connectivity, cells_of, spring)
        largest = max(lengths.values(), default=0.0) or 1.0
        by_length = {}
        for position, cell in enumerate(cells_of(spring["cells"]), start=1):
            node = next(int(node) for node in connectivity[cell] if int(node) in line_nodes)
            length = lengths.get(node, 0.0)
            by_length.setdefault(round(length / largest, 9), (length, []))[1].append(position)
        common = max(sorted(by_length), key=lambda key: len(by_length[key][1]))

        def occurrence(group, length):
            vale = tuple(float(k) * length for k in spring["VALE"])
            return {"GROUP_MA": (group,), "CARA": spring["CARA"], "VALE": vale, "REPERE": "LOCAL"}

        apart = []
        for key in sorted(by_length):
            if key == common:
                continue
            length, positions = by_length[key]
            made += 1
            group = f"TK_{made}"
            groups.extend(picked(group, "GROUP_MA", spring["cells"], positions))
            occurrences.append(occurrence(group, length))
            apart.append(group)
        group = spring["cells"]
        if apart:
            made += 1
            group = f"TK_{made}"
            groups.append({"NOM": group, "DIFFE": (spring["cells"], *apart)})
        occurrences.append(occurrence(group, by_length[common][0]))
    return occurrences, groups


def _node_lengths(points, connectivity, cells_of, spring):
    """The nodes of a spring's line, and the length each stands for: half the length of each segment of the line
    that it ends, of those inside the spring's stretches where it has any (line_spring_occurrences)."""
    line_nodes, lengths = set(), {}
    for nodes in _segments(connectivity, cells_of, spring["line"]):
        line_nodes.update(nodes)
        if "stretches" in spring and not _in_stretches(points[nodes].mean(axis=0), spring["stretches"]):
            continue
        half = float(np.linalg.norm(points[nodes[0]] - points[nodes[1]])) / 2
        for node in nodes:
            lengths[node] = lengths.get(node, 0.0) + half
    return line_nodes, lengths


def _segments(connectivity, cells_of, line):
    """The two nodes of each segment of a curve connection's line, given by its group."""
    segments = [[int(node) for node in connectivity[cell]] for cell in cells_of(line)]
    for nodes in segments:
        if len(nodes) != 2:
            raise ValueError(
                f"The connection {line} is meshed with segments of {len(nodes)} nodes; the length a node stands for is "
                "defined for segments of two nodes only"
            )
    return segments


def line_load_occurrences(points, connectivity, cells_of, nodes_of, lines):
    """The FORCE_NODALE occurrences, as keyword dictionaries, of the loads along curve connections, a list for each
    load case, and the CREA_GROUP_NO occurrences making the node groups they need.

    Each segment of a line gives its two nodes the load on it by the lever rule, so that the nodes hold its force and
    its moment. Each line is {"line": the group of its segments and of its nodes, "start", "along": its first point and
    its direction, "loads": [{"values": the force and the moment for each load case, six components, "stretches":
    [(start, end, and the values at the start, the middle and the end)], "points": [(place, value)]}]}: a load per
    length that is the quadratic through the three values, times "values", along a stretch, and a load at a point, by
    the distance along the line. The nodes of a line with the same loads share a group, LN_1, LN_2, ..., and the groups
    of the lines with the same loads an occurrence. A case whose loads cancel at every node has an occurrence of none,
    as AFFE_CHAR_MECA takes no empty list.

    points: the coordinates of the mesh's nodes, numbered from 0; connectivity: the nodes of each cell, numbered from 0;
    cells_of(name), nodes_of(name): the cells and the nodes of a group, in the order the mesh lists them."""
    points = np.asarray(points, dtype=float)
    taken, made = {}, 0
    for line in lines:
        segments = np.array(_segments(connectivity, cells_of, line["line"]))
        for load in line["loads"]:
            shares = np.bincount(segments.ravel(), segment_shares(points, segments, line, load).ravel())
            for node in np.unique(segments).tolist():
                # A node two lines meet at takes the loads of both: an occurrence would replace another's.
                _, values = taken.setdefault(node, (line["line"], np.zeros(np.shape(load["values"]))))
                values += shares[node] * np.asarray(load["values"], dtype=float)
    largest = max((np.abs(values).max() for _, values in taken.values()), default=0.0) or 1.0
    alike = {}
    for node, (line, values) in taken.items():
        _, by_line = alike.setdefault(np.round(values / largest, 12).tobytes(), (values, {}))
        by_line.setdefault(line, []).append(node)
    groups, occurrences = [], [[] for _ in (lines[0]["loads"][0]["values"] if lines else ())]
    for values, by_line in alike.values():
        if np.abs(values).max() <= 1e-12 * largest:
            continue
        names = []
        for line, nodes in by_line.items():
            made += 1
            names.append(f"LN_{made}")
            groups += group_of_nodes(nodes_of, names[-1], nodes, line)
        for case, load in zip(occurrences, values):
            components = {name: float(v) for name, v in zip(("FX", "FY", "FZ", "MX", "MY", "MZ"), load) if v}
            if components:
                case.append({"GROUP_NO": tuple(names), **components})
    for case in occurrences:
        if not case:
            case.append({"GROUP_NO": (lines[0]["line"],), "FX": 0.0})
    return occurrences, groups


def segment_shares(points, segments, line, load):
    """What each segment of a line gives its two nodes, a row for each, of a load along it (line_load_occurrences)
    whose values are one."""
    places = (points[segments] - np.asarray(line["start"], dtype=float)) @ np.asarray(line["along"], dtype=float)
    low = places.argmin(axis=1)
    lows, highs = places.min(axis=1), places.max(axis=1)
    shares = np.zeros(places.shape)

    def give(which, at, amounts):
        far = (at - lows[which]) / (highs[which] - lows[which])
        shares[which, low[which]] += amounts * (1.0 - far)
        shares[which, 1 - low[which]] += amounts * far

    for start, end, *values in load["stretches"]:
        which = np.flatnonzero((lows < end) & (highs > start))
        first, last = np.maximum(lows[which], start), np.minimum(highs[which], end)
        # A quadratic times the lever's share is a cubic, which two Gauss points integrate exactly.
        for sign in (-1.0, 1.0):
            at = (first + last) / 2 + sign * (last - first) / (2 * np.sqrt(3.0))
            t = (2 * at - start - end) / (end - start)
            value = values[0] * t * (t - 1) / 2 + values[1] * (1 - t * t) + values[2] * t * (t + 1) / 2
            give(which, at, value * (last - first) / 2)
    for place, value in load["points"]:
        which = np.maximum(lows - place, place - highs).argmin()
        give(which, min(max(place, lows[which]), highs[which]), value)
    return shares


def _in_stretches(point, stretches):
    """Whether a point of a line lies strictly between the ends of one of the stretches of it."""
    for start, end in stretches:
        start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
        t = float((point - start) @ (end - start)) / float((end - start) @ (end - start))
        if 0.0 < t < 1.0:
            return True
    return False


def redundant_by_rank(edges):
    """The rows left out, in order, each one the rows kept before it span. Each edge is (node a, node b, rows,
    row index, tag): a row ties the translation (or the rotation) of node a to that of node b, or to the ground,
    along rows["axes"][index]. Returns (rows, row index, tag) of each row left out."""
    nodes = {}
    for a, b, *_ in edges:
        for node in (a, b):
            if node != GROUND:
                nodes.setdefault(node, len(nodes))
    # An orthonormal basis of the rows kept so far, in its first `count` rows: no more than the columns.
    basis = np.empty((3 * len(nodes), 3 * len(nodes)))
    count = 0
    dropped = []
    for a, b, rows, i, tag in edges:
        axis = np.asarray(rows["axes"][i], dtype=float)
        row = np.zeros(3 * len(nodes))
        for node, sign in ((a, 1.0), (b, -1.0)):
            if node != GROUND:
                row[3 * nodes[node] : 3 * nodes[node] + 3] += sign * axis
        norm = float(np.linalg.norm(row))
        kept = basis[:count]
        residual = row - kept.T @ (kept @ row)
        residual -= kept.T @ (kept @ residual)
        left = float(np.linalg.norm(residual))
        if left <= DEPENDENT * norm:
            dropped.append((rows, i, tag))
        else:
            basis[count] = residual / left
            count += 1
    return dropped


def plan_surface_ties(points, nodes_of, holders, supports, tolerance):
    """The LIAISON_GROUP occurrences of the surface supports' rows, as keyword dictionaries, and the CREA_GROUP_NO
    occurrences making the node groups they leave out: (ties, groups).

    A surface support holds the nodes of a member inside it to the ground, one row per direction. supports, in
    order: {"node": the member, "group": its nodes inside the support, "rows": [{"axis", "DDL_1", "COEF_MULT_1",
    "DDL_2", "COEF_MULT_2"}]}. The other rows that may hold a node there are the holders: {"node", "group", "links":
    [{"to", "axes", "sans"}]}, a connection's own rows to the ground ("to" None) and a relation's rows from the
    member's nodes to the connection's, each row left out on the nodes of its "sans" groups. Code_Aster refuses rows
    that repeat others. So at each place where a support's node meets other nodes of these groups, a support's row
    is left out at the node when the rows there before it, the holders' and the earlier supports', imply it. The
    nodes a row is left out at get a node group of their own, FS_1, FS_2, ..., picked from the support's group
    (group_of_nodes); a row left out at all its nodes is not written.

    points: the coordinates of the mesh's nodes, numbered from 0, (x, y) taken at z = 0; nodes_of(name): the nodes of
    a node group, in the order the mesh lists them, none when the mesh has no such group."""
    points = np.asarray(points, dtype=float)
    points = np.hstack([points, np.zeros((len(points), 3 - points.shape[1]))])
    group = _node_sets(nodes_of)
    owners = list(holders) + [_as_holder(support) for support in supports]
    dropped = _left_out(points, owners, len(holders), group, tolerance)
    return _support_ties(supports, len(holders), dropped, group, nodes_of)


def _as_holder(support):
    """A surface support as plan_surface_ties takes the holders: its member's nodes held to the ground along the
    axis of each of its rows."""
    rows = support["rows"]
    link = {"to": None, "axes": [row["axis"] for row in rows], "sans": [[] for _ in rows]}
    return {"node": support["node"], "group": support["group"], "links": [link]}


def _left_out(points, owners, first, group, tolerance):
    """The nodes each support's row is left out at, by (owner index, row index): at each place where a support's
    node meets the nodes of other groups, the rows of the supports there that the rows before them imply
    (redundant_by_rank). owners: the holders, then, from index `first`, the supports (_as_holder)."""
    at = _nodes_at(points, owners, group, tolerance)
    dropped, done = {}, set()
    for k in range(first, len(owners)):
        for node in sorted(group(owners[k]["group"])):
            if (node, k) in done:
                continue
            here = at(points[node])
            done.update((n, j) for n, j in here if j >= first)
            if {j for _, j in here} == {k}:
                continue
            for _, i, j in redundant_by_rank(_rows_here(here, owners, group)):
                if j >= first:
                    dropped.setdefault((j, i), set()).update(n for n, owner in here if owner == j)
    return dropped


def _nodes_at(points, owners, group, tolerance):
    """at(place): the (node, owner index) of the owners' nodes within the tolerance of a place. The nodes of every
    group are kept in cells of the tolerance's size, so that a place looks in the 27 cells around it alone."""

    def cell(place):
        return tuple(int(v) for v in np.floor(np.asarray(place) / tolerance))

    cells = {}
    for k, owner in enumerate(owners):
        for node in sorted(group(owner["group"])):
            cells.setdefault(cell(points[node]), []).append((node, k))

    def at(place):
        x, y, z = cell(place)
        near = [
            found
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            for dz in (-1, 0, 1)
            for found in cells.get((x + dx, y + dy, z + dz), ())
        ]
        return [(node, k) for node, k in near if np.linalg.norm(points[node] - place) <= tolerance]

    return at


def _rows_here(here, owners, group):
    """The rows that hold the nodes at a place, as redundant_by_rank takes them, (node a, node b, link, row index,
    owner index): each owner's rows to the ground and to a node present there, in the order of the owners, less those
    left out on a group that holds a node there. here: the (node, owner index) of each node at the place."""
    present = {owners[j]["node"] for _, j in here}
    nodes_here = {n for n, _ in here}
    edges = []
    for j in sorted({j for _, j in here}):
        for link in owners[j]["links"]:
            if link["to"] is not None and link["to"] not in present:
                continue
            to = GROUND if link["to"] is None else link["to"]
            edges += [
                (owners[j]["node"], to, link, i, j)
                for i in range(len(link["axes"]))
                if not any(group(name) & nodes_here for name in link["sans"][i])
            ]
    return edges


def _support_ties(supports, first, dropped, group, nodes_of):
    """The LIAISON_GROUP occurrences of the supports' rows, each less the nodes it is left out at (_left_out), and
    the CREA_GROUP_NO occurrences making the groups of those nodes: (ties, groups)."""
    ties, groups, made = [], [], 0
    for k, support in enumerate(supports, start=first):
        own = (support["group"],)
        whole = group(support["group"])
        for i, row in enumerate(support["rows"]):
            left_out = dropped.get((k, i), set()) & whole
            if left_out == whole:
                continue
            sans = ()
            if left_out:
                made += 1
                sans = (f"FS_{made}",)
                groups += group_of_nodes(nodes_of, sans[0], sorted(left_out), support["group"])
            ties.append(tie_occurrence(own, own, row, sans))
    return ties, groups
