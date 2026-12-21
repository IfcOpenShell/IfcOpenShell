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

"""Placement matrices, also with IfcOpenShell releases that lack ifcopenshell.util.placement.get_placement.

ifc2ca reads every placement through get_placement below. Releases up to 0.9.0.post1 lack
ifcopenshell.util.placement.get_placement; with them the placement is read here. This module can go
once ifc2ca requires a release that has the function.
"""

import ifcopenshell.util.placement
import numpy as np


def get_placement(placement=None) -> np.ndarray:
    """Return a placement as a 4x4 matrix, in the file's length unit.

    Calls ifcopenshell.util.placement.get_placement where IfcOpenShell has it. Otherwise an
    IfcPlacement is read by get_axis2placement, with its x axis projected onto the plane normal to its
    z axis as IFC defines it, an IfcLocalPlacement is composed with its parents, and None gives the
    identity matrix.
    """
    if hasattr(ifcopenshell.util.placement, "get_placement"):
        return ifcopenshell.util.placement.get_placement(placement)
    if placement is None:
        return np.eye(4)
    if placement.is_a("IfcLocalPlacement"):
        return get_placement(placement.PlacementRelTo) @ get_placement(placement.RelativePlacement)
    if placement.is_a("IfcPlacement"):
        return _project_x_axis(ifcopenshell.util.placement.get_axis2placement(placement))
    raise ValueError(
        f"{placement.is_a()} is read only with an IfcOpenShell that has ifcopenshell.util.placement.get_placement"
    )


def _project_x_axis(matrix: np.ndarray) -> np.ndarray:
    # Released get_axis2placement keeps RefDirection as given when it is not normal to Axis.
    z = matrix[:3, 2] / np.linalg.norm(matrix[:3, 2])
    x = matrix[:3, 0] - np.dot(matrix[:3, 0], z) * z
    x = x / np.linalg.norm(x)
    projected = matrix.copy()
    projected[:3, 0], projected[:3, 1], projected[:3, 2] = x, np.cross(z, x), z
    return projected
