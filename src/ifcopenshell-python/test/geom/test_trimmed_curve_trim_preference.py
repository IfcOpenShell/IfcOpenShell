# This file was generated with the assistance of an AI coding tool.

import pytest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.shape


def rectangle_of_trimmed_lines(model, cartesian, preference):
    """A 1 x 0.5 rectangle as four IfcTrimmedCurves on IfcLines, trimmed either by
    points or by parameters, with the given MasterRepresentation."""
    corners = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.5), (0.0, 0.5)]
    segments = []
    for start, end in zip(corners, corners[1:] + corners[:1]):
        length = abs(end[0] - start[0]) + abs(end[1] - start[1])
        direction = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
        line = model.createIfcLine(
            model.createIfcCartesianPoint(start),
            model.createIfcVector(model.createIfcDirection(direction), 1.0),
        )
        if cartesian:
            trims = ([model.createIfcCartesianPoint(start)], [model.createIfcCartesianPoint(end)])
        else:
            trims = ([model.createIfcParameterValue(0.0)], [model.createIfcParameterValue(length)])
        curve = model.createIfcTrimmedCurve(line, trims[0], trims[1], True, preference)
        segments.append(model.createIfcCompositeCurveSegment("CONTINUOUS", True, curve))
    return model.createIfcCompositeCurve(segments, False)


@pytest.mark.parametrize(
    "cartesian, preference",
    [(True, "PARAMETER"), (False, "CARTESIAN"), (True, "CARTESIAN"), (False, "PARAMETER")],
)
def test_the_trim_representation_present_is_used_whatever_the_preference_says(cartesian, preference):
    model = ifcopenshell.file(schema="IFC4")
    profile = model.createIfcArbitraryClosedProfileDef(
        "AREA", None, rectangle_of_trimmed_lines(model, cartesian, preference)
    )
    solid = model.createIfcExtrudedAreaSolid(
        profile,
        model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0))),
        model.createIfcDirection((0.0, 0.0, 1.0)),
        2.0,
    )
    settings = ifcopenshell.geom.settings()
    geometry = ifcopenshell.geom.create_shape(settings, solid, geometry_library="opencascade")
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(1.0, rel=1e-6)
