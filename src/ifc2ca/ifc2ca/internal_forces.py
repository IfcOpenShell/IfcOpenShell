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

import h5py
import numpy as np

from .ca2ifc import _tagged_cells, get_item_data
from .errors import Ifc2CAError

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


def member_cells(result, group: str, member: dict) -> list[tuple[str, int, list[int]]]:
    """The elements of a member's group: the type of each, its place among the cells of the type, and its nodes, those
    of a surface element in order round it."""
    cells = []
    for cell_type in ("line",) if member["geometry_type"] == "Edge" else ("triangle", "quad"):
        block, rows = _tagged_cells(result, cell_type, group)
        cells += [(cell_type, row, block.data[row].tolist()) for row in rows]
    return cells


def member_forces(result, forces: list[dict], group: str, member: dict, joints=()) -> tuple[list[int], list[dict]]:
    """The nodes of a member, in the order of get_item_data, and for each instant the internal forces there, one list
    per component: at each node the mean over the member's own elements that meet there. A node of `joints` between the
    ends of a curve member stands twice, with the forces before it along the member, then with those after it."""
    nodes, meeting = [], []
    for node, before, after in _elements_at_nodes(result, group, member):
        sides = [before, after] if node in joints and before and after else [before + after]
        nodes += [node] * len(sides)
        meeting += sides
    components = CURVE_FORCES if member["geometry_type"] == "Edge" else SURFACE_FORCES
    by_instant = []
    for by_type in forces:
        means = [np.mean([by_type[kind][:, cell, corner] for kind, cell, corner in side], axis=0) for side in meeting]
        by_instant.append(dict(zip(components, np.array(means).T.tolist(), strict=True)))
    return nodes, by_instant


def _elements_at_nodes(result, group: str, member: dict) -> list[tuple[int, list, list]]:
    """Each node of a member with the places in read_element_forces' arrays, (type, element, node of the element), of
    its values on the member's elements that meet there: on a curve member those of the element before the node and of
    the one after it, on a surface member all of them after it."""
    order = {int(node): i for i, node in enumerate(get_item_data(result, group, member)["points"])}
    before: dict[int, list] = {node: [] for node in order}
    after: dict[int, list] = {node: [] for node in order}
    for cell_type, cell, nodes in member_cells(result, group, member):
        far_end = max(nodes, key=lambda node: order[node]) if cell_type == "line" else None
        for corner, node in enumerate(nodes):
            (before if node == far_end else after)[node].append((cell_type, cell, corner))
    return [(node, before[node], after[node]) for node in order]
