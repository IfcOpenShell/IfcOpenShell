# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Thomas Krijnen <thomas@aecgeeks.com>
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

# This file was generated with the assistance of an AI coding tool.

"""Tests for the start direction of the horizontal zero length segment that ends a layout.

The zero length segment faces the direction in which the layout ends, in any quadrant, including
a layout ending due north or south, where the x component of that direction is zero.
"""

import math

import numpy as np
import pytest

import ifcopenshell.api.alignment
import ifcopenshell.api.context
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import test.bootstrap
from ifcopenshell.api.alignment._update_zero_length_segment_placement import _update_zero_length_segment_placement

A = ifcopenshell.api.alignment
TOLERANCE = 1e-9

DIRECTIONS = {
    "east": 0.0,
    "north-east": math.pi / 4,
    "north": math.pi / 2,
    "north-west": 3 * math.pi / 4,
    "west": math.pi,
    "south-west": -3 * math.pi / 4,
    "south": -math.pi / 2,
    "south-east": -math.pi / 4,
}


def new_file():
    f = ifcopenshell.api.project.create_file(version="IFC4X3_ADD2")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject")
    ifcopenshell.api.unit.assign_unit(f, units=[ifcopenshell.api.unit.add_si_unit(f, unit_type="LENGTHUNIT")])
    ifcopenshell.api.context.add_context(f, context_type="Model")
    return f


def add_line(f, layout, direction):
    return A.create_layout_segment(
        f,
        layout,
        f.createIfcAlignmentHorizontalSegment(
            StartPoint=f.createIfcCartesianPoint((0.0, 0.0)),
            StartDirection=direction,
            StartRadiusOfCurvature=0.0,
            EndRadiusOfCurvature=0.0,
            SegmentLength=100.0,
            PredefinedType="LINE",
        ),
    )


def angle_between(a, b):
    """The difference of two angles, in (-pi, pi]"""
    return math.remainder(a - b, 2 * math.pi)


@test.bootstrap.requires_ifc4x3
@pytest.mark.parametrize("direction", DIRECTIONS.values(), ids=DIRECTIONS.keys())
def test_end_segment_faces_the_end_of_the_layout(direction):
    f = new_file()
    alignment = A.create(f, "A")
    layout = A.get_horizontal_layout(alignment)
    add_line(f, layout, direction)

    end_segment = layout.IsNestedBy[0].RelatedObjects[-1]
    assert end_segment.DesignParameters.SegmentLength == 0.0
    assert abs(angle_between(end_segment.DesignParameters.StartDirection, direction)) < TOLERANCE

    # the business logic agrees with the geometry
    ratios = A.get_curve(alignment).Segments[-1].Placement.RefDirection.DirectionRatios
    assert abs(angle_between(end_segment.DesignParameters.StartDirection, math.atan2(ratios[1], ratios[0]))) < TOLERANCE


@test.bootstrap.requires_ifc4x3
@pytest.mark.parametrize("dy", [1.0, -1.0], ids=["north", "south"])
def test_end_segment_due_north_or_south(dy):
    # a layout ending due north or south, as computed, has a placement whose RefDirection x component is exactly zero
    f = new_file()
    layout = A.get_horizontal_layout(A.create(f, "A"))
    add_line(f, layout, 0.0)
    end_segment = layout.IsNestedBy[0].RelatedObjects[-1]

    placement = np.eye(4)
    placement[0:2, 0] = (0.0, dy)
    placement[0:2, 1] = (-dy, 0.0)
    placement[0:2, 3] = (10.0, 20.0)
    _update_zero_length_segment_placement(f, end_segment, placement)

    assert end_segment.DesignParameters.StartPoint.Coordinates == (10.0, 20.0)
    assert end_segment.DesignParameters.StartDirection == math.copysign(math.pi / 2, dy)
