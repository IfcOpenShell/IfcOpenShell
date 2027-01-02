# This file was generated with the assistance of an AI coding tool.

import pytest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.shape

OUTER = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
HOLE = [(1.0, 1.0), (1.0, 2.0), (2.0, 2.0), (2.0, 1.0)]


def create_model(schema):
    model = ifcopenshell.file(schema=schema)
    placement = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0)), None, None)
    context = model.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, placement, None)
    units = model.createIfcUnitAssignment([model.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")])
    model.createIfcProject(ifcopenshell.guid.new(), None, "Test", None, None, None, None, [context], units)
    return model, placement, context


def create_curve(model, curve_type, points):
    if curve_type == "IfcPolyline":
        return model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in points + points[:1]])
    if curve_type == "IfcIndexedPolyCurve":
        return model.createIfcIndexedPolyCurve(model.createIfcCartesianPointList2D(points), None, False)
    closed = points + points[:1]
    segments = [
        model.createIfcCompositeCurveSegment(
            "CONTINUOUS", True, model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in part])
        )
        for part in (closed[:3], closed[2:])
    ]
    return model.createIfcCompositeCurve(segments, False)


@pytest.mark.parametrize("curve_type", ["IfcPolyline", "IfcIndexedPolyCurve", "IfcCompositeCurve"])
@pytest.mark.parametrize("reverse_inner", [False, True])
def test_curve_bounded_plane_inner_boundary_is_a_hole(curve_type, reverse_inner):
    model, placement, _ = create_model("IFC4")
    inner = HOLE[::-1] if reverse_inner else HOLE
    surface = model.createIfcCurveBoundedPlane(
        model.createIfcPlane(placement),
        create_curve(model, curve_type, OUTER),
        [create_curve(model, curve_type, inner)],
    )
    for geometry_library in ("opencascade", "hybrid-cgal-simple-opencascade"):
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), surface, geometry_library=geometry_library)
        # The 1 x 1 inner boundary is a hole in the 4 x 3 outer boundary.
        assert ifcopenshell.util.shape.get_area(shape) == pytest.approx(11.0)


@pytest.mark.parametrize("degenerate_boundary", ["inner", "outer"])
def test_curve_bounded_plane_degenerate_boundary(degenerate_boundary):
    model, placement, _ = create_model("IFC4")
    point = create_curve(model, "IfcPolyline", [(1.0, 1.0)])  # Closed polyline with one distinct point.
    outer = point if degenerate_boundary == "outer" else create_curve(model, "IfcPolyline", OUTER)
    inner = point if degenerate_boundary == "inner" else create_curve(model, "IfcPolyline", HOLE)
    surface = model.createIfcCurveBoundedPlane(model.createIfcPlane(placement), outer, [inner])
    ifcopenshell.get_log()
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), surface)
    log = ifcopenshell.get_log()
    assert not shape.faces
    assert "Invalid polyline with 1 points" in log
    assert "Unexpected topology" in log


def test_curve_bounded_plane_shared_boundary_curve():
    # The hole of a wall surface is the outer boundary of a window surface with a
    # 0.5 x 0.5 hole. The iterator caches mapped items, so marking the shared curve
    # for one surface must not change the other, also when the wall is used again.
    model, placement, context = create_model("IFC4")
    hole = create_curve(model, "IfcPolyline", HOLE)
    wall = model.createIfcCurveBoundedPlane(
        model.createIfcPlane(placement), create_curve(model, "IfcPolyline", OUTER), [hole]
    )
    window_hole = [(1.25, 1.25), (1.25, 1.75), (1.75, 1.75), (1.75, 1.25)]
    window = model.createIfcCurveBoundedPlane(
        model.createIfcPlane(placement), hole, [create_curve(model, "IfcPolyline", window_hole)]
    )
    for name, surface in (("wall1", wall), ("window", window), ("wall2", wall)):
        representation = model.createIfcShapeRepresentation(context, "Body", "Surface", [surface])
        model.createIfcBuildingElementProxy(
            ifcopenshell.guid.new(),
            Name=name,
            ObjectPlacement=model.createIfcLocalPlacement(None, placement),
            Representation=model.createIfcProductDefinitionShape(None, None, [representation]),
        )
    iterator = ifcopenshell.geom.iterator(ifcopenshell.geom.settings(), model, 1)
    areas = {}
    assert iterator.initialize()
    while True:
        shape = iterator.get()
        areas[shape.name] = ifcopenshell.util.shape.get_area(shape.geometry)
        if not iterator.next():
            break
    assert areas == {"wall1": pytest.approx(11.0), "window": pytest.approx(0.75), "wall2": pytest.approx(11.0)}
