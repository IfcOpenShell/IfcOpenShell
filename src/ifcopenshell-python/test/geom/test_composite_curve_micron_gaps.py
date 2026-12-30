# This file was generated with the assistance of an AI coding tool.

import math

import pytest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.shape

# The slab profile of test file 394 (Tekla): a line, an arc and a two-segment polyline. The
# arc's end points miss the neighbouring lines by 0.8 um, far above the 1e-5 mm precision the
# file declares, so the wire builder has to move the line end points onto the arc.
CENTRE = (-5.33688269626141, 2.38016166772575)
RADIUS = 6.0067
REF_DIRECTION = (0.918142144559406, -0.396251185971545)
ARC_END_PARAMETER = 0.611932271796247
ARC_START = (0.178120956420418, 0.0)
ARC_END = (0.544650207415994, 3.6)
DEPTH = 0.35


def arc_point(parameter):
    cx, cy = CENTRE
    ux, uy = REF_DIRECTION
    return (
        cx + RADIUS * (math.cos(parameter) * ux - math.sin(parameter) * uy),
        cy + RADIUS * (math.cos(parameter) * uy + math.sin(parameter) * ux),
    )


def profile_area():
    points = [(0.0, 0.0), ARC_START]
    n = 20000
    points += [arc_point(ARC_END_PARAMETER * i / n) for i in range(1, n)]
    points += [ARC_END, (0.0, 3.6)]
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))) / 2.0


def test_arc_ends_a_micron_off_the_lines_still_extrude():
    for end in (ARC_START, ARC_END):
        assert 5e-7 < math.dist(end, arc_point(0.0 if end is ARC_START else ARC_END_PARAMETER)) < 1e-6

    model = ifcopenshell.file(schema="IFC4")
    model.createIfcProject(
        ifcopenshell.guid.new(),
        None,
        "project",
        None,
        None,
        None,
        None,
        [
            model.createIfcGeometricRepresentationContext(
                None,
                "Model",
                3,
                1e-8,
                model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0))),
                None,
            )
        ],
        model.createIfcUnitAssignment(
            [
                model.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE"),
                model.createIfcSIUnit(None, "PLANEANGLEUNIT", None, "RADIAN"),
            ]
        ),
    )
    point = lambda xy: model.createIfcCartesianPoint(xy)
    circle = model.createIfcCircle(
        model.createIfcAxis2Placement2D(point(CENTRE), model.createIfcDirection(REF_DIRECTION)), RADIUS
    )
    arc = model.createIfcTrimmedCurve(
        circle,
        [model.createIfcParameterValue(0.0)],
        [model.createIfcParameterValue(ARC_END_PARAMETER)],
        True,
        "PARAMETER",
    )
    segments = [
        model.createIfcCompositeCurveSegment(
            "CONTINUOUS", True, model.createIfcPolyline([point((0.0, 0.0)), point(ARC_START)])
        ),
        model.createIfcCompositeCurveSegment("CONTINUOUS", True, arc),
        model.createIfcCompositeCurveSegment(
            "DISCONTINUOUS", True, model.createIfcPolyline([point(ARC_END), point((0.0, 3.6)), point((0.0, 0.0))])
        ),
    ]
    profile = model.createIfcArbitraryClosedProfileDef("AREA", None, model.createIfcCompositeCurve(segments, False))
    solid = model.createIfcExtrudedAreaSolid(
        profile,
        model.createIfcAxis2Placement3D(point((0.0, 0.0, 0.0))),
        model.createIfcDirection((0.0, 0.0, 1.0)),
        DEPTH,
    )

    settings = ifcopenshell.geom.settings()
    settings.set("mesher-linear-deflection", 1e-5)
    geometry = ifcopenshell.geom.create_shape(settings, solid, geometry_library="opencascade")
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(profile_area() * DEPTH, rel=1e-4)
