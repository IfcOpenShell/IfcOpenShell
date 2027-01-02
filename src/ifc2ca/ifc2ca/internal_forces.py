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

"""The internal forces of the members, from the forces at the nodes of each of their elements.

Those are read from the result file of a Code_Aster run with h5py. meshlane, which reads the rest, takes the values at
the nodes of the elements in another order than the file's. The parts of the MED file read here:

CHA/<field>: a field. Its attribute NOM holds the names of its components.
CHA/<field>/<instant>/NOE.<type>/<profile>: its values on one type of element (SE2, TR3, QU4). The attributes NBR and NGA
    are the number of elements of the type and of nodes of an element. CO holds the values, component by component; in
    each component, the elements one after the other; in each element, its nodes in turn.
PROFILS/<profile>/PFL: for a field written on some of a type's elements, which ones, from 1."""

from __future__ import annotations

from itertools import combinations

import h5py
import numpy as np

from .ca2ifc import _tagged_cells, get_item_data, getGroupName
from .connectivity import model_tolerance
from .errors import Ifc2CAError
from .geometry import geometry_distance, line_stretches_met
from .load_transfer import holds, loads_along
from .runtime import segment_shares

CURVE_FORCES = ("N", "VY", "VZ", "MT", "MFY", "MFZ")
# The transverse shear forces, QX and QY, are not written.
SURFACE_FORCES = ("NXX", "NYY", "NXY", "MXX", "MYY", "MXY")
# The fields the command file writes the forces in (export_results.jinja), of the curve and of the surface members.
_FIELDS = {"CURVE_ELEMENT_FORCE": CURVE_FORCES, "SURFACE_ELEMENT_FORCE": SURFACE_FORCES}
# The types of the members' elements, as MED and as meshlane name them.
_TYPES = {"SE2": "line", "TR3": "triangle", "QU4": "quad"}
# MED's name for the profile of a field written on every element of a type.
_EVERY_ELEMENT = "MED_NO_PROFILE_INTERNAL"


def read_element_forces(rmed_path) -> list[dict[str, np.ndarray]]:
    """The forces at the nodes of the elements, for each instant in turn by type of element ("line", "triangle",
    "quad"): an array by component (CURVE_FORCES, SURFACE_FORCES), element in the order of meshlane's cells, and node
    of the element. NaN on the elements of no member, such as springs."""
    with h5py.File(rmed_path, "r") as med:
        fields = [name for name in _FIELDS if name in med["CHA"]]
        if not fields:
            raise Ifc2CAError(
                f"{rmed_path} has no field {' or '.join(_FIELDS)}, which InternalForces are read from: an earlier "
                "ifc2ca wrote it. Run Code_Aster again to get them"
            )
        forces: list[dict] = [{} for _ in med["CHA"][fields[0]]]
        for name in fields:
            for by_type, instant in zip(forces, med["CHA"][name].values(), strict=True):
                for support, values in instant.items():
                    cell_type = _TYPES[support.removeprefix("NOE.")]
                    by_type[cell_type] = _by_component(med, med["CHA"][name], values, _FIELDS[name])
    return forces


def _by_component(med, field, values, components: tuple) -> np.ndarray:
    """The values of a field on the elements of one type in one instant, by component, element and node."""
    ((profile, held),) = values.items()
    names = field.attrs["NOM"].decode().split()
    elements, corners = held.attrs["NBR"], held.attrs["NGA"]
    rows = slice(None) if profile == _EVERY_ELEMENT else med["PROFILS"][profile]["PFL"][()] - 1
    forces = np.full((len(names), elements, corners), np.nan)
    forces[:, rows] = held["CO"][()].reshape(len(names), -1, corners)
    return forces[[names.index(component) for component in components]]


def element_forces(rmed_path, result, data: dict, scope: str) -> list[dict[str, np.ndarray]]:
    """The forces at the nodes of the elements of a run (read_element_forces), with the loads along curve connections
    that Code_Aster has at the nodes put back on the elements (_add_line_loads). scope: LC or COMB."""
    forces = read_element_forces(rmed_path)
    _add_line_loads(result, forces, data, scope)
    return forces


def _add_line_loads(result, forces: list[dict], data: dict, scope: str):
    """Add to the forces of the curve members' elements the load each has from a curve connection along it. Code_Aster
    takes that load at the nodes, so that it leaves out of an element's forces the half of the element beside each node,
    which at a support goes straight into it: the shear at the end of a beam was less than its reaction. An element's
    force at its first node is greater by the part of its load the node took, and at its second less by that node's
    part. A load at a point that a node is at is there already. An element is left as it is where something else may
    carry the load along it, a second member or a support, as what each carries is not known apart (_loaded_alone)."""
    tolerance = model_tolerance(data)
    points = np.asarray(result.points, dtype=float)
    for conn in data["connections"]:
        line = loads_along(conn, len(data["load_cases"])) if conn["geometry_type"] == "Edge" else {"loads": []}
        members = _joined_to(data, conn) if line["loads"] else []
        for member in members:
            cells = _loaded_alone(result, points, data, member, conn, tolerance)
            if not cells:
                continue
            block, _ = _tagged_cells(result, "line", getGroupName(member["ref_id"]))
            segments = np.array([block.data[cell] for cell in cells])
            x = points[segments[:, 1]] - points[segments[:, 0]]
            x /= np.linalg.norm(x, axis=1)[:, None]
            y = np.broadcast_to(member["orientation"][1], x.shape)
            axes = np.stack([x, y, np.cross(x, y)], axis=1)
            places = (points[segments] - line["start"]) @ line["along"]
            low, high = places.min(axis=1) + tolerance, places.max(axis=1) - tolerance
            for load in line["loads"]:
                values = np.array(load["values"], dtype=float)
                if scope == "COMB":
                    values = np.array([case["factors"] for case in data["load_combinations"]], dtype=float) @ values
                inside = [point for point in load["points"] if ((low < point[0]) & (point[0] < high)).any()]
                # By component, element and node, as the forces are: more at the first node, less at the second.
                shares = segment_shares(points, segments, line, load | {"points": inside}) * np.array([1.0, -1.0])
                for by_type, value in zip(forces, values, strict=True):
                    local = np.hstack([axes @ value[:3], axes @ value[3:]])
                    by_type["line"][:, cells] += local.T[:, :, None] * shares


def _joined_to(data: dict, conn: dict) -> list[dict]:
    """The members related to a connection."""
    ref = conn["ref_id"]
    return [m for m in data["members"] if any(rel["related_connection"] == ref for rel in m["connections"])]


def _loaded_alone(result, points, data: dict, member: dict, conn: dict, tolerance: float) -> list[int]:
    """The elements of a curve member along a curve connection that carry a load along it by themselves: those that no
    line or surface connection of the member runs along, this one or another, that the ground holds or that another
    member lies along too."""
    if member["geometry_type"] != "Edge":
        return []
    connections = {c["ref_id"]: c for c in data["connections"]}
    carriers = []
    for rel in member["connections"]:
        other = connections[rel["related_connection"]]
        if other["geometry_type"] == "Vertex":
            continue
        if holds(other):
            carriers.append((other["geometry"], other["geometry_type"]))
        for beside in _joined_to(data, other):
            if beside is not member and other["geometry_type"] == "Face":
                carriers.append((other["geometry"], "Face"))
            elif beside is not member:
                carriers += [(ends, "Edge") for ends in _stretch_ends(beside, other, tolerance)]
    alone = []
    for _, cell, nodes in member_cells(result, getGroupName(member["ref_id"]), member):
        middle = points[nodes].mean(axis=0)
        on = any(
            geometry_distance(middle, "Vertex", ends, "Edge") <= tolerance
            for ends in _stretch_ends(member, conn, tolerance)
        )
        if on and not any(geometry_distance(middle, "Vertex", *carrier) <= tolerance for carrier in carriers):
            alone.append(cell)
    return alone


def _stretch_ends(member: dict, conn: dict, tolerance: float) -> list[tuple]:
    """The two ends of each stretch of a curve connection's line that a member lies along."""
    a, b = np.array(conn["geometry"], dtype=float)
    u = (b - a) / np.linalg.norm(b - a)
    return [(a + start * u, a + end * u) for start, end in line_stretches_met(member, conn, tolerance)]


def member_cells(result, group: str, member: dict) -> list[tuple[str, int, list[int]]]:
    """The elements of a member's group: the type of each, its place among the cells of the type, and its nodes, those
    of a surface element in order round it."""
    cells = []
    for cell_type in ("line",) if member["geometry_type"] == "Edge" else ("triangle", "quad"):
        block, rows = _tagged_cells(result, cell_type, group)
        cells += [(cell_type, row, block.data[row].tolist()) for row in rows]
    return cells


def member_forces(result, forces: list[dict], group: str, member: dict, by_side=True) -> tuple[list[int], list[dict]]:
    """The nodes of a member, and for each instant the internal forces there, one list per component: the mean over the
    member's own elements on each side of a node (member_sides). A node with two sides stands twice in the lists. With
    by_side false every node stands once, with the mean over all the member's elements there."""
    nodes, sides = zip(*member_sides(result, group, member, by_side), strict=True)
    components = CURVE_FORCES if member["geometry_type"] == "Edge" else SURFACE_FORCES
    by_instant = []
    for by_type in forces:
        means = [np.mean([by_type[kind][:, cell, corner] for kind, cell, corner in side], axis=0) for side in sides]
        by_instant.append(dict(zip(components, np.array(means).T.tolist(), strict=True)))
    return list(nodes), by_instant


def member_sides(result, group: str, member: dict, by_side=True) -> list[tuple[int, list[tuple[str, int, int]]]]:
    """Each side of each node of a member: the node, and the member's elements on that side. An element is given by its
    place in read_element_forces' arrays: (type, element, node of the element). Nodes are in the order of get_item_data.

    A node has one side, with all the member's elements there, unless a connection may make the forces jump (_cuts).
    There a curve member has two between its ends: the element before the node, then the element after it. On a surface
    member, elements that share an edge at the node are on one side, unless the edge is cut; the sides are in the order
    of their first elements in member_cells. With by_side false every node has one side."""
    order = {int(node): i for i, node in enumerate(get_item_data(result, group, member)["points"])}
    cells = member_cells(result, group, member)
    if member["geometry_type"] == "Edge":
        cells.sort(key=lambda cell: min(order[node] for node in cell[2]))
    meeting: dict[int, list] = {node: [] for node in order}
    for cell_type, cell, nodes in cells:
        for corner, node in enumerate(nodes):
            neighbours = {nodes[corner - 1], nodes[(corner + 1) % len(nodes)]}
            meeting[node].append(((cell_type, cell, corner), neighbours))
    cuts = _cuts(result, group, member, order) if by_side else {}
    return [(node, side) for node, elements in meeting.items() for side in _sides(elements, cuts.get(node, set()))]


def _cuts(result, group: str, member: dict, order: dict[int, int]) -> dict[int, set[int]]:
    """The nodes of a member where a connection may make its forces jump, each with the nodes on the same connections.

    On a surface member these are the nodes on a curve connection, and the edges between two of them are cut. On a curve
    member they are the first and the last node along it (order) on each connection: one node for a point connection, or
    for a line that crosses the member."""
    curve = member["geometry_type"] == "Edge"
    cuts: dict[int, set[int]] = {}
    for rel in member["connections"]:
        for kind in ("0DC", "1DC", "2DC") if curve else ("1DC",):
            name = f"{group}_{kind}_{getGroupName(rel['related_connection'])}"
            nodes = sorted(map(int, result.point_sets.get(name, ())), key=lambda node: order[node])
            jumps = nodes[:1] + nodes[-1:] if curve else nodes
            for node in jumps:
                cuts.setdefault(node, set()).update(nodes)
    return cuts


def _sides(elements: list[tuple], cut: set[int]) -> list[list[tuple]]:
    """The elements at a node, each with its two neighbours of the node, grouped by side. Two that share a neighbour
    share the edge to it, and are on one side unless the neighbour is in cut. Where cut is empty all are on one side."""
    places = [place for place, _ in elements]
    if not cut:
        return [places]
    side_of = list(range(len(elements)))  # The side of each element, numbered by the first element on it.
    for i, j in combinations(range(len(elements)), 2):
        if (elements[i][1] & elements[j][1]) - cut:
            first, other = sorted((side_of[i], side_of[j]))
            side_of = [first if side == other else side for side in side_of]
    return [[place for place, of in zip(places, side_of) if of == side] for side in sorted(set(side_of))]
