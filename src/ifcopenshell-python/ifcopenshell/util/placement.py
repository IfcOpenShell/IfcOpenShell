# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.

from collections.abc import Iterable
from typing import Literal, Optional

import numpy as np
import numpy.typing as npt

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.unit

MatrixType = np.ndarray[tuple[int, int], np.dtype[np.float64]]
"""A 4x4 (or 3x3) matrix: `np.ndarray[tuple[int, int], np.dtype[np.float64]]`."""


def a2p(o: Iterable[float], z: Iterable[float], x: Iterable[float]) -> MatrixType:
    """Converts a location, X, and Z axis vector to a 4x4 transformation matrix

    IFC uses a right-handed coordinate system, so it is not necessary to
    provide the Y axis.

    :param o: The origin (i.e. location) of the matrix
    :param z: The +Z vector / axis of the matrix
    :param x: The +X vector / axis of the matrix
    :return: A 4x4 numpy matrix
    """
    x = np.asarray(x) / np.linalg.norm(x)
    z = np.asarray(z) / np.linalg.norm(z)
    y = np.cross(z, x)
    y = y / np.linalg.norm(y)
    x = np.cross(y, z)  # Project X onto the plane normal to Z, as IfcBuildAxes does
    r = np.eye(4)
    r[:-1, :-1] = x, y, z
    r[-1, :-1] = o
    return r.T


def get_placement(
    placement: Optional[ifcopenshell.entity_instance] = None, should_return_si: bool = False
) -> MatrixType:
    """Parse an object or coordinate placement into a 4x4 transformation matrix

    If an IfcObjectPlacement is provided, this is the fully composed matrix
    with all of its parents.

    .. code::

        [ [ x_x, y_x, z_x, x   ]
          [ x_y, y_y, z_y, y   ]
          [ x_z, y_z, z_z, z   ]
          [ 0.0, 0.0, 0.0, 1.0 ] ]

    Example:

    .. code:: python

        placement = file.by_type("IfcBeam")[0].ObjectPlacement
        matrix = ifcopenshell.util.placement.get_placement(placement)

    :param placement: The IfcObjectPlacement, IfcPlacement or
        IfcCartesianTransformationOperator entity. None gives the identity
        matrix.
    :param should_return_si: Return the translation in metres instead of the
        file's length unit.
    :return: A 4x4 numpy matrix
    """
    if placement is None:
        return np.eye(4)
    mat4: MatrixType = np.array(ifcopenshell.geom.map_shape(ifcopenshell.geom.settings(), placement).components)
    if not should_return_si:
        # map_shape does not respect the "convert-back-units" setting, so we need to apply the unit scale ourselves
        factor = ifcopenshell.util.unit.calculate_unit_scale(placement.file)
        mat4[:3, 3] /= factor
    return mat4


def _operator_placement(inst: ifcopenshell.entity_instance, should_return_si: bool) -> MatrixType:
    origin = np.zeros(3)
    coordinates: tuple[float, ...] = inst.LocalOrigin.Coordinates
    origin[: len(coordinates)] = coordinates
    if should_return_si:
        origin *= ifcopenshell.util.unit.calculate_unit_scale(inst.file)
    axes = np.eye(3)
    directions: tuple[Optional[ifcopenshell.entity_instance], ...] = (
        inst.Axis1,
        inst.Axis2,
        getattr(inst, "Axis3", None),
    )
    for axis, direction in zip(axes, directions):
        if direction:
            ratios: tuple[float, ...] = direction.DirectionRatios
            axis[: len(ratios)] = ratios
    matrix = a2p(origin, axes[2], axes[0])
    # Mirror when the supplied Axis2 opposes the right-handed Y axis
    if matrix[:3, 1].dot(axes[1]) < 0.0:
        matrix[:3, 1] *= -1.0
    scale = inst.Scale or 1.0
    scales = [scale, scale, scale if inst.is_a("IfcCartesianTransformationOperator3D") else 1.0]
    if inst.is_a("IfcCartesianTransformationOperator3DnonUniform"):
        scales[1] = inst.Scale2 if inst.Scale2 is not None else scale
        scales[2] = inst.Scale3 if inst.Scale3 is not None else scale
    elif inst.is_a("IfcCartesianTransformationOperator2DnonUniform"):
        scales[1] = inst.Scale2 if inst.Scale2 is not None else scale
    matrix[:3, :3] *= scales
    return matrix


def get_mappeditem_transformation(item: ifcopenshell.entity_instance) -> MatrixType:
    """Parse an IfcMappedItem into a 4x4 transformation matrix

    Mapped items take a representation with an origin and transform them with a
    cartesian transformation operation. This function returns the final
    transformation matrix.

    :param item: The IfcMappedItem entity
    :return: A 4x4 numpy transformation matrix
    """
    return get_placement(item.MappingTarget) @ get_placement(item.MappingSource.MappingOrigin)


def get_storey_elevation(storey: ifcopenshell.entity_instance) -> float:
    """Get the Z elevation in project units of a buildling storey

    Building storeys store elevation in two possible locations: the Z value of
    its placement, or as a fallback the ``Elevation`` attribute.

    :param storey: The IfcBuildingStorey entity
    :return: The elevation in project units
    """
    if storey.ObjectPlacement:
        matrix = get_placement(storey.ObjectPlacement)
        return matrix[2][3]
    return getattr(storey, "Elevation", 0.0) or 0.0


def get_grid_axis_coordinates(axis: ifcopenshell.entity_instance) -> np.ndarray[tuple[int, int], np.dtype[np.float64]]:
    """Get the points a grid axis runs through, in world coordinates

    A grid axis curve is defined in the object coordinate system of the IfcGrid
    it belongs to. The points returned have that grid's placement applied, so
    axes from different grids in the same file can be compared and intersected
    directly. Coordinates are in project length units, and 2D points get a Z of
    0.0 before the placement is applied.

    The points are those of the polygon the geometry engine approximates the
    curve with, in the order the curve walks them: a straight segment gives its
    two ends, and an arc, circle or ellipse is subdivided following the default
    geometry settings. Polylines, indexed poly curves, trimmed curves, composite
    curves, circles, ellipses and the IFC4X3 alignment curves are read.

    Example:

    .. code:: python

        axis = file.by_type("IfcGridAxis")[0]
        points = ifcopenshell.util.placement.get_grid_axis_coordinates(axis)
        start, end = points[0], points[-1]

    :param axis: The IfcGridAxis entity
    :raises ValueError: If the axis has no AxisCurve, belongs to no IfcGrid, or
        its curve is unbounded or can not be interpreted.
    :return: An (n, 3) numpy array of points
    """
    curve = axis.AxisCurve
    if curve is None:
        raise ValueError(f"IfcGridAxis #{axis.id()} {axis.AxisTag!r} has no AxisCurve")
    grids = axis.PartOfU or axis.PartOfV or axis.PartOfW
    if not grids:
        raise ValueError(f"IfcGridAxis #{axis.id()} {axis.AxisTag!r} belongs to no IfcGrid")

    settings = ifcopenshell.geom.settings()

    def sample(item: ifcopenshell.ifcopenshell_wrapper.item) -> list[npt.NDArray[np.float64]]:
        if isinstance(item, ifcopenshell.ifcopenshell_wrapper.loop):
            points: list[npt.NDArray[np.float64]] = []
            tolerance: float = settings.get("precision")
            for edge in item.children:
                segment = sample(edge)
                if points and np.linalg.norm(np.array(points[-1]) - segment[0]) < tolerance:
                    segment = segment[1:]
                points.extend(segment)
            if item.closed and len(points) > 1 and np.linalg.norm(np.array(points[0]) - points[-1]) > tolerance:
                points.append(points[0])
            return points
        if isinstance(item, ifcopenshell.ifcopenshell_wrapper.trimmed_curve):
            end = 1.0
        elif isinstance(item, (ifcopenshell.ifcopenshell_wrapper.circle, ifcopenshell.ifcopenshell_wrapper.ellipse)):
            end = 2 * np.pi
        else:
            raise ValueError(f"IfcGridAxis #{axis.id()} {axis.AxisTag!r} has an unbounded {curve.is_a()} as AxisCurve")
        count = len(item.to_polygon(settings)) - 1
        return [item.evaluate(0, end * i / count) for i in range(count + 1)]

    try:
        item = ifcopenshell.geom.map_shape(settings, curve)
        if item is None:
            raise ValueError(f"IfcGridAxis #{axis.id()} {axis.AxisTag!r} has an AxisCurve that can not be interpreted")
        if isinstance(item, ifcopenshell.ifcopenshell_wrapper.function_item):
            evaluator = ifcopenshell.ifcopenshell_wrapper.function_item_evaluator(settings, item)
            points = [np.array(evaluator.evaluate(u))[:3, 3] for u in evaluator.evaluation_points()]
        else:
            points = sample(item)
    except RuntimeError as error:
        raise ValueError(
            f"IfcGridAxis #{axis.id()} {axis.AxisTag!r} has an AxisCurve that can not be interpreted: {error}"
        ) from error

    local = np.ones((len(points), 4))
    # map_shape does not respect the "convert-back-units" setting, so we need to apply the unit scale ourselves
    local[:, :3] = np.array(points) / ifcopenshell.util.unit.calculate_unit_scale(axis.file)
    matrix = get_placement(grids[0].ObjectPlacement)
    return (matrix @ local.T).T[:, :3]


def rotation(angle: float, axis: Literal["X", "Y", "Z"], is_degrees=True) -> MatrixType:
    """Create a 4x4 numpy matrix representing an euler rotation

    :param angle: The angle of rotation
    :param axis: The axis to rotate around, either X, Y, or Z.
    :param is_degrees: Whether or not the angle is specified in degrees or
        radians. Defaults to true (i.e. degrees).
    :return: A 4x4 numpy rotation matrix
    """
    theta = np.radians(angle) if is_degrees else angle
    cos, sin = np.cos(theta), np.sin(theta)

    # fmt: off
    if axis == "X":
        return np.array([
            [1, 0, 0, 0],
            [0, cos, -sin, 0],
            [0, sin, cos, 0],
            [0, 0, 0, 1]
        ])
    elif axis == "Y":
        return np.array([
            [cos, 0, sin, 0],
            [0, 1, 0, 0],
            [-sin, 0, cos, 0],
            [0, 0, 0, 1]
        ])
    elif axis == "Z":
        return np.array([
            [cos, -sin, 0, 0],
            [sin, cos, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 1]
        ])
    # fmt: on
