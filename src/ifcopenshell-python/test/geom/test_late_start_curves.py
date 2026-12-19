# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Michael Yoder <myoder@desertspringscivil.com>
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

"""Curves and sweeps on an IfcGradientCurve whose vertical starts past the start of its base curve.

The gradient curve's domain is then [vertical start, vertical end], not [0, length]: a straight alignment 0 to 400
along +X with a vertical from 150 to 350 is evaluated from 150 to 350. Distances along it are absolute, so a section
or an offset placed at 250 is evaluated at 250.
"""

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.alignment
import ifcopenshell.api.context
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.geom
from ifcopenshell import ifcopenshell_wrapper


@pytest.fixture
def ifc_file() -> ifcopenshell.file:
    file = ifcopenshell.file(schema="IFC4X3_ADD2")
    project = ifcopenshell.api.root.create_entity(file, ifc_class="IfcProject", name="Late start")
    length = ifcopenshell.api.unit.add_si_unit(file, unit_type="LENGTHUNIT")
    angle = ifcopenshell.api.unit.add_si_unit(file, unit_type="PLANEANGLEUNIT")
    ifcopenshell.api.unit.assign_unit(file, units=[length, angle])
    ifcopenshell.api.context.add_context(file, context_type="Model")
    site = ifcopenshell.api.root.create_entity(file, ifc_class="IfcSite", name="Site")
    ifcopenshell.api.aggregate.assign_object(file, products=[site], relating_object=project)
    return file


def gradient_curve(file: ifcopenshell.file, start: float) -> ifcopenshell.entity_instance:
    alignment = ifcopenshell.api.alignment.create_by_pi_method(file, "A", [(0.0, 0.0), (400.0, 0.0)], [])
    vertical = ifcopenshell.api.alignment.add_vertical_layout(file, alignment)
    ifcopenshell.api.alignment.layout_vertical_alignment_by_pi_method(
        file, vertical, [(start, 10.0), (350.0, 12.0)], []
    )
    return ifcopenshell.api.alignment.get_curve(alignment)


def lateral(file, curve, offsets, distances) -> list[float]:
    """The lateral offset of an IfcOffsetCurveByDistances through ``offsets`` (distance, lateral), at ``distances``."""
    values = [
        file.createIfcPointByDistanceExpression(
            DistanceAlong=file.createIfcLengthMeasure(d), OffsetLateral=y, BasisCurve=curve
        )
        for d, y in offsets
    ]
    offset_curve = file.createIfcOffsetCurveByDistances(BasisCurve=curve, OffsetValues=values)
    settings = ifcopenshell.geom.settings()
    evaluator = ifcopenshell_wrapper.function_item_evaluator(
        settings, ifcopenshell_wrapper.map_shape(settings, offset_curve)
    )
    return [float(np.array(evaluator.evaluate(d)).T[3, 1]) for d in distances]


def sweep_extent(file, curve, start, end) -> tuple[float, float]:
    """The x extent of a 12 x 0.5 rectangle swept as an IfcSectionedSolidHorizontal from ``start`` to ``end``."""
    points = [(-6.0, 0.0), (6.0, 0.0), (6.0, 0.5), (-6.0, 0.5), (-6.0, 0.0)]
    polyline = file.createIfcIndexedPolyCurve(Points=file.createIfcCartesianPointList2D(points), SelfIntersect=False)
    profile = file.createIfcArbitraryClosedProfileDef(ProfileType="AREA", OuterCurve=polyline)
    positions = [
        file.createIfcAxis2PlacementLinear(
            Location=file.createIfcPointByDistanceExpression(
                DistanceAlong=file.createIfcLengthMeasure(d), BasisCurve=curve
            )
        )
        for d in (start, end)
    ]
    solid = file.createIfcSectionedSolidHorizontal(
        Directrix=curve, CrossSections=[profile, profile], CrossSectionPositions=positions
    )
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), solid)
    verts = np.array(shape.verts).reshape(-1, 3)
    return float(verts[:, 0].min()), float(verts[:, 0].max())


def test_offsets_are_placed_at_their_distances(ifc_file):
    """0 at 150 rising to 10 at 350: before the fix the spans were laid out from 0 and read 0, 0 and 0.5."""
    curve = gradient_curve(ifc_file, 150.0)
    assert lateral(ifc_file, curve, [(150.0, 0.0), (350.0, 10.0)], (150.0, 250.0, 340.0)) == pytest.approx(
        [0.0, 5.0, 9.5], abs=1e-6
    )


def test_offsets_cut_at_both_ends_of_the_curve(ifc_file):
    """0 at 100 rising to 10 at 400, on a curve from 150 to 350: both ends are cut from the authored line."""
    curve = gradient_curve(ifc_file, 150.0)
    assert lateral(ifc_file, curve, [(100.0, 0.0), (400.0, 10.0)], (150.0, 250.0, 350.0)) == pytest.approx(
        [5.0 / 3.0, 5.0, 25.0 / 3.0], abs=1e-6
    )


def test_offsets_cut_at_both_ends_of_a_curve_starting_at_0(ifc_file):
    """0 at -50 rising to 10 at 400, on a curve from 0 to 350: before the fix the cut span kept its uncut length and
    read 1.111, 4.184 and 7.257."""
    curve = gradient_curve(ifc_file, 0.0)
    assert lateral(ifc_file, curve, [(-50.0, 0.0), (400.0, 10.0)], (0.0, 175.0, 350.0)) == pytest.approx(
        [10.0 / 9.0, 5.0, 80.0 / 9.0], abs=1e-6
    )


def test_offsets_on_a_curve_starting_at_0_are_unchanged(ifc_file):
    curve = gradient_curve(ifc_file, 0.0)
    assert lateral(ifc_file, curve, [(150.0, 0.0), (350.0, 10.0)], (100.0, 150.0, 250.0, 340.0)) == pytest.approx(
        [0.0, 0.0, 5.0, 9.5], abs=1e-6
    )


@pytest.mark.parametrize("start, end", [(150.0, 350.0), (250.0, 350.0)])
def test_a_sweep_reaches_the_end_of_the_curve(ifc_file, start, end):
    """Before the fix the sweep was clamped to the curve's length (200): 150..350 was built to 200, and 250..350 was
    an empty domain."""
    curve = gradient_curve(ifc_file, 150.0)
    # 0.01: the section follows the 1 % grade, so its 0.5 high profile leans 0.005 along
    assert sweep_extent(ifc_file, curve, start, end) == pytest.approx((start, end), abs=0.01)
