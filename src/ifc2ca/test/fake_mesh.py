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

"""A mesh standing in for the one Code_Aster reads, for the tests of what the command file works out on it, and the
forces of the elements of a stand-in result file."""

from __future__ import annotations

import numpy as np


def element_forces(result):
    """What internal_forces.read_element_forces gives for a stand-in result file: on each element, the forces its
    ELEMENT_FORCE fields hold at the element's nodes, an instant each."""
    nodal = [values[:, :6] for name, values in result.point_data.items() if name.startswith("ELEMENT_FORCE")]
    return [{block.type: np.moveaxis(values[block.data], 2, 0) for block in result.cells} for values in nodal]


class FakeMesh:
    """The few calls the command file makes on Code_Aster's mesh, over given nodes and node groups, and the cells
    and cell groups its planners take."""

    def __init__(self, points, groups=None, connectivity=(), cell_groups=None):
        self.points = np.asarray(points, dtype=float)
        self.groups = dict(groups or {})
        self.connectivity = list(connectivity)
        self.cell_groups = dict(cell_groups or {})

    def getNumberOfNodes(self):
        return len(self.points)

    def getCoordinates(self):
        values = self.points.ravel().tolist()
        return type("Coordinates", (), {"getValues": lambda self: values})()

    def getNodes(self, name):
        return list(self.groups[name])

    def hasGroupOfNodes(self, name):
        return name in self.groups

    def make_node_groups(self, occurrences):
        """Make the node groups as DEFI_GROUP does from CREA_GROUP_NO, the occurrences in order."""
        _make(self.groups, occurrences, "GROUP_NO")

    def make_cell_groups(self, occurrences):
        """Make the cell groups as DEFI_GROUP does from CREA_GROUP_MA, the occurrences in order."""
        _make(self.cell_groups, occurrences, "GROUP_MA")


def _make(groups, occurrences, keyword):
    """Add to the groups each occurrence's: a run of positions in a group (NUME_INIT, NUME_FIN), the union of groups
    (UNION), or a group less others (DIFFE)."""
    for occurrence in occurrences:
        if "NUME_INIT" in occurrence:
            items = groups[occurrence[keyword]][occurrence["NUME_INIT"] - 1 : occurrence["NUME_FIN"]]
        elif "UNION" in occurrence:
            items = [item for name in occurrence["UNION"] for item in groups[name]]
        else:
            first, *others = occurrence["DIFFE"]
            items = [item for item in groups[first] if not any(item in groups[name] for name in others)]
        groups[occurrence["NOM"]] = items
