# This file was generated with the assistance of an AI coding tool.
from pathlib import Path

import ifcopenshell

from ...fixture_generate import normalize_header, pass_if, write_fixture


def placement(f, x=0.0):
    return f.createIfcAxis2Placement3D(
        f.createIfcCartesianPoint((x, 0.0, 0.0)),
        f.createIfcDirection((0.0, 0.0, 1.0)),
        f.createIfcDirection((1.0, 0.0, 0.0)),
    )

for case in ("equal_values", "equal_precision", "shared", "near_equal_precision", "near", "different"):
    f = ifcopenshell.file(schema="IFC4")
    first = placement(f)
    x = 1.0 if case == "different" else 1e-5 if case.startswith("near") else 0.0
    second = first if case == "shared" else placement(f, x)
    precision = 1e-4 if case in ("equal_precision", "near_equal_precision") else 1e-5
    f.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-4, first)
    f.createIfcGeometricRepresentationContext(None, "Model", 3, precision, second)
    valid = case in ("equal_precision", "shared", "near_equal_precision")
    normalize_header(f)
    write_fixture(f, __file__, pass_if(valid), f"comparison-wcs-{case}")

for case in ("shared", "equal_values", "different"):
    f = ifcopenshell.file(schema="IFC4")
    first = f.createIfcVertexPoint(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    second = (
        first
        if case == "shared"
        else f.createIfcVertexPoint(f.createIfcCartesianPoint((1.0 if case == "different" else 0.0, 0.0, 0.0)))
    )
    edge = f.createIfcEdge(first, second)
    oriented_edge = f.createIfcOrientedEdge(EdgeElement=edge, Orientation=True)
    f.createIfcEdgeLoop((oriented_edge,))
    normalize_header(f)
    write_fixture(f, __file__, pass_if(case == "shared"), f"comparison-loop-{case}")

    f = ifcopenshell.file(schema="IFC4")
    first = f.createIfcPlane(placement(f))
    second = first if case == "shared" else f.createIfcPlane(placement(f, 1.0 if case == "different" else 0.0))
    curve = f.createIfcPolyline(
        (f.createIfcCartesianPoint((0.0, 0.0, 0.0)), f.createIfcCartesianPoint((0.0, 1.0, 0.0)))
    )
    reference = f.createIfcPolyline((f.createIfcCartesianPoint((0.0, 0.0)), f.createIfcCartesianPoint((0.0, 1.0))))
    pcurves = (f.createIfcPcurve(first, reference), f.createIfcPcurve(second, reference))
    f.createIfcIntersectionCurve(curve, pcurves, "CURVE3D")
    normalize_header(f)
    write_fixture(f, __file__, pass_if(case == "different"), f"comparison-surfaces-{case}")
