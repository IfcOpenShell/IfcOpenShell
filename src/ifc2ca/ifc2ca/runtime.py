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
was written from. The command file carries this module's source (scriptCodeAster), so it uses numpy alone."""

import numpy as np

# The ground, at the other end of a row that holds a node alone.
GROUND = ("ground",)

# A row is implied by the rows kept before it when less than this fraction of it lies outside their span: two
# ties along axes about 1e-4 radians apart are one.
DEPENDENT = 1e-4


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


def plan_surface_ties(points, nodes_of, set_group, holders, supports, tolerance):
    """The LIAISON_GROUP occurrences of the surface supports' rows, as keyword dictionaries.

    A surface support holds the nodes of a member inside it to the ground, one row per direction. supports, in
    order: {"node": the member, "group": its nodes inside the support, "rows": [{"axis", "DDL_1", "COEF_MULT_1",
    "DDL_2", "COEF_MULT_2"}]}. The other rows that may hold a node there are the holders: {"node", "group", "links":
    [{"to", "axes", "sans"}]}, a connection's own rows to the ground ("to" None) and a relation's rows from the
    member's nodes to the connection's, each row left out on the nodes of its "sans" groups. Code_Aster refuses rows
    that repeat others. So at each place where a support's node meets other nodes of these groups, a support's row
    is left out at the node when the rows there before it, the holders' and the earlier supports', imply it. The
    nodes a row is left out at get a node group of their own, made with set_group; a row left out at all its nodes
    is not written.

    points: the coordinates of the mesh's nodes, numbered from 0, (x, y) taken at z = 0; nodes_of(name): the nodes of
    a node group, none when the mesh has no such group; set_group(name, nodes): makes a node group."""
    points = np.asarray(points, dtype=float)
    points = np.hstack([points, np.zeros((len(points), 3 - points.shape[1]))])
    members = {}

    def group(name):
        if name not in members:
            members[name] = set(int(node) for node in nodes_of(name))
        return members[name]

    owners = list(holders) + [
        {"node": support["node"], "group": support["group"], "links": [{"to": None, "axes": [], "sans": []}]}
        for support in supports
    ]
    for owner, support in zip(owners[len(holders) :], supports):
        owner["links"][0]["axes"] = [row["axis"] for row in support["rows"]]
        owner["links"][0]["sans"] = [[] for _ in support["rows"]]
    first = len(holders)

    # The nodes of every group in cells of the tolerance's size, to find the nodes at a place at once.
    def cell(place):
        return tuple(int(v) for v in np.floor(np.asarray(place) / tolerance))

    cells = {}
    for k, owner in enumerate(owners):
        for node in sorted(group(owner["group"])):
            cells.setdefault(cell(points[node]), []).append((node, k))

    def at(place):
        x, y, z = cell(place)
        found = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for node, k in cells.get((x + dx, y + dy, z + dz), ()):
                        if np.linalg.norm(points[node] - place) <= tolerance:
                            found.append((node, k))
        return found

    dropped, done = {}, set()
    for k in range(first, len(owners)):
        for node in sorted(group(owners[k]["group"])):
            if (node, k) in done:
                continue
            here = at(points[node])
            done.update((n, j) for n, j in here if j >= first)
            present = {owners[j]["node"] for _, j in here}
            if {j for _, j in here} == {k}:
                continue
            nodes_here = {n for n, _ in here}
            edges = []
            for j in sorted({j for _, j in here}):
                for link in owners[j]["links"]:
                    if link["to"] is not None and link["to"] not in present:
                        continue
                    for i in range(len(link["axes"])):
                        if not any(group(name) & nodes_here for name in link["sans"][i]):
                            edges.append((owners[j]["node"], GROUND if link["to"] is None else link["to"], link, i, j))
            for link, i, j in redundant_by_rank(edges):
                if j >= first:
                    dropped.setdefault((j, i), set()).update(n for n, owner in here if owner == j)

    ties, made = [], 0
    for k, support in enumerate(supports, start=first):
        whole = group(support["group"])
        for i, row in enumerate(support["rows"]):
            left_out = dropped.get((k, i), set()) & whole
            if left_out == whole:
                continue
            tie = {key: row[key] for key in ("DDL_1", "COEF_MULT_1", "DDL_2", "COEF_MULT_2")}
            tie.update(GROUP_NO_1=(support["group"],), GROUP_NO_2=(support["group"],), COEF_IMPO=0.0)
            if left_out:
                made += 1
                name = f"FS_{made}"
                set_group(name, sorted(left_out))
                tie["SANS_GROUP_NO"] = (name,)
            ties.append(tie)
    return ties
