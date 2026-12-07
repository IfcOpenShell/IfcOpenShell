# This file was generated with the assistance of an AI coding tool.

import re

import pytest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.shape


def cutter_faces(model, lo, hi, corner_offset=0.0):
    """A box whose top is two planes hinged on the y=lo[1] edge with different slopes.

    The two top faces meet the side face on that edge at a corner the side face has no
    vertex for (a T-junction), and corner_offset pushes that corner outwards so it sits
    beside the side face's edge instead of on it, the way faceted breps from ArchiCAD
    arrive (test file 380-2). The two top faces are not coplanar, so face merging cannot
    remove the junction."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    xm = (x0 + x1) / 2.0
    za, zb = z1 + 0.05, z1 + 0.10
    corner = (xm, y0 - corner_offset, z1)

    def face(points):
        loop = model.createIfcPolyLoop([model.createIfcCartesianPoint(p) for p in points])
        return model.createIfcFace([model.createIfcFaceOuterBound(loop, True)])

    return [
        face([(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)]),
        face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
        face([(x1, y0, z0), (x1, y1, z0), (x1, y1, zb), (x1, y0, z1)]),
        face([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, za)]),
        face([(x1, y1, z0), (x0, y1, z0), (x0, y1, za), (xm, y1, za), (xm, y1, zb), (x1, y1, zb)]),
        face([(x0, y0, z1), corner, (xm, y1, za), (x0, y1, za)]),
        face([corner, (x1, y0, z1), (x1, y1, zb), (xm, y1, zb)]),
        face([corner, (xm, y1, zb), (xm, y1, za)]),
    ]


def cut_box_by_brep(corner_offset):
    model = ifcopenshell.file(schema="IFC4")
    # ArchiCAD declares a 1e-5 mm precision; IfcOpenShell clamps that to 1e-7 m.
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
        model.createIfcUnitAssignment([model.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")]),
    )
    body = model.createIfcExtrudedAreaSolid(
        model.createIfcRectangleProfileDef(
            "AREA", None, model.createIfcAxis2Placement2D(model.createIfcCartesianPoint((0.5, 0.5))), 1.0, 1.0
        ),
        model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0))),
        model.createIfcDirection((0.0, 0.0, 1.0)),
        1.0,
    )
    cutter = model.createIfcFacetedBrep(
        model.createIfcClosedShell(cutter_faces(model, (0.3, 0.3, 0.6), (0.7, 0.7, 1.2), corner_offset))
    )
    result = model.createIfcBooleanResult("DIFFERENCE", body, cutter)
    settings = ifcopenshell.geom.settings()
    geometry = ifcopenshell.geom.create_shape(settings, result, geometry_library="opencascade")
    return geometry, ifcopenshell.get_log()


def smallest_operand_features(log):
    return [float(m) for m in re.findall(r"minimum operand feature=([0-9.e+-]+)", log)]


def test_a_corner_within_tolerance_of_an_edge_is_not_a_feature():
    geometry, log = cut_box_by_brep(corner_offset=1.5e-7)
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(1.0 - 0.4 * 0.4 * 0.4, rel=1e-6)
    features = smallest_operand_features(log)
    assert features
    assert min(features) > 1e-3


def test_a_corner_beyond_the_tolerances_still_counts():
    geometry, log = cut_box_by_brep(corner_offset=3e-7)
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(1.0 - 0.4 * 0.4 * 0.4, rel=1e-6)
    assert min(smallest_operand_features(log)) == pytest.approx(3e-7, rel=1e-3)
