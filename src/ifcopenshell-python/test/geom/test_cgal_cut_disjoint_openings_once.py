# This file was generated with the assistance of an AI coding tool.

"""Openings that cannot touch each other are cut from the body in one go.

The CGAL kernel used to cut every opening from the result of the previous
cut, so each intersection was an intersection of intersections and the exact
coordinates and triangle counts compounded with every opening. Openings whose
bounding boxes are disjoint are now concatenated and cut at once; openings
that may touch are still cut one after another. Both groups appear here.
"""

import pytest

import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.template
import ifcopenshell.util.shape

# A 12 m long, 0.3 m thick, 3 m high wall along X.
WALL_VOLUME = 12.0 * 0.3 * 3.0
# Ten 0.5 m x 0.5 m windows through the wall, 1 m apart.
DISJOINT_OPENINGS = [(0.5 + i, 1.0 + i / 10.0) for i in range(10)]
# Two doors overlapping each other by 0.2 m, cut one after another.
OVERLAPPING_OPENINGS = [(10.5, 0.0), (10.8, 0.0)]
OPENINGS_VOLUME = len(DISJOINT_OPENINGS) * 0.5 * 0.3 * 0.5 + (0.3 + 0.5) * 0.3 * 0.5


def build_wall():
    model = ifcopenshell.template.create()
    history = model.by_type("IfcOwnerHistory")[0]
    context = model.by_type("IfcGeometricRepresentationContext")[0]

    def point(*coords):
        return model.createIfcCartesianPoint([float(c) for c in coords])

    def extrusion(x0, y0, x1, y1, z0, height):
        outline = [point(x0, y0), point(x1, y0), point(x1, y1), point(x0, y1), point(x0, y0)]
        profile = model.createIfcArbitraryClosedProfileDef("AREA", None, model.createIfcPolyline(outline))
        position = model.createIfcAxis2Placement3D(point(0, 0, z0))
        return model.createIfcExtrudedAreaSolid(profile, position, model.createIfcDirection([0.0, 0.0, 1.0]), height)

    def product(ifc_class, item, relative_to=None):
        placement = model.createIfcLocalPlacement(relative_to, model.createIfcAxis2Placement3D(point(0, 0, 0)))
        representation = model.createIfcShapeRepresentation(context, "Body", "SweptSolid", [item])
        shape = model.createIfcProductDefinitionShape(None, None, [representation])
        return model.create_entity(
            ifc_class,
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=history,
            ObjectPlacement=placement,
            Representation=shape,
        )

    wall = product("IfcWall", extrusion(0.0, 0.0, 12.0, 0.3, 0.0, 3.0))
    for x, z in DISJOINT_OPENINGS + OVERLAPPING_OPENINGS:
        opening = product("IfcOpeningElement", extrusion(x, -0.1, x + 0.5, 0.4, z, 0.5), wall.ObjectPlacement)
        model.createIfcRelVoidsElement(ifcopenshell.guid.new(), history, None, None, wall, opening)
    return model, wall


def test_cgal_cuts_disjoint_openings_at_once():
    if not ifcopenshell.geom.has_geometry_library("cgal"):
        pytest.skip("cgal geometry kernel is unavailable")
    model, wall = build_wall()
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall, geometry_library="cgal")
    volume = ifcopenshell.util.shape.get_volume(shape.geometry)
    assert volume == pytest.approx(WALL_VOLUME - OPENINGS_VOLUME, abs=1e-3)
