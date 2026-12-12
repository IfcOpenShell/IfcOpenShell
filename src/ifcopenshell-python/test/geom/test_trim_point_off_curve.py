# This file was generated with the assistance of an AI coding tool.

import pytest

import ifcopenshell
import ifcopenshell.geom


def test_a_trim_point_off_its_line_is_reported_before_the_curve_fails():
    # The 2018 export in test file 452 rounds the line directions to five digits, so the
    # Cartesian trim points no longer lie on the basis line, which the informal proposition on
    # IfcTrimmedCurve requires. Here the end point sits 1 mm off a 2 m line.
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
                1e-5,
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
    start, end = (0.0, 0.0, 0.0), (2.0, 0.001, 0.0)
    line = model.createIfcLine(
        model.createIfcCartesianPoint(start),
        model.createIfcVector(model.createIfcDirection((1.0, 0.0, 0.0)), 2.0),
    )
    curve = model.createIfcTrimmedCurve(
        line, [model.createIfcCartesianPoint(start)], [model.createIfcCartesianPoint(end)], True, "CARTESIAN"
    )
    settings = ifcopenshell.geom.settings()
    settings.set("dimensionality", ifcopenshell.ifcopenshell_wrapper.CURVES)
    with pytest.raises(RuntimeError):
        ifcopenshell.geom.create_shape(settings, curve, geometry_library="opencascade")
    log = ifcopenshell.get_log()
    assert "GEO417" in log
    assert "0.001" in log
