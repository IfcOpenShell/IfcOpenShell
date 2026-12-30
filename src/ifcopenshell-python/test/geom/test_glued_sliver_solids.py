# This file was generated with the assistance of an AI coding tool.

import math

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.shape

LENGTH, WIDTH, THICKNESS, CUT = 8000.0, 6000.0, 300.0, 29.0  # mm


def lowered_slab(tilt, inset=0.0):
    # A box slab whose whole top is lowered by CUT with an IfcPolygonalBoundedHalfSpace,
    # the way Revit writes shape-edited sloped floors (#347): the polygon is the footprint
    # and the Position axis is tilted about X, so the lateral faces of the half space are
    # a fraction of a millimetre inside the vertical slab sides at the cut plane.
    model = ifcopenshell.file(schema="IFC4")
    origin = model.createIfcCartesianPoint((0.0, 0.0, 0.0))
    z = model.createIfcDirection((0.0, 0.0, 1.0))
    x = model.createIfcDirection((1.0, 0.0, 0.0))
    world = model.createIfcAxis2Placement3D(origin, z, x)
    units = model.createIfcUnitAssignment([model.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")])
    context = model.createIfcGeometricRepresentationContext(None, "Model", 3, 0.01, world, None)
    model.createIfcProject(ifcopenshell.guid.new(), None, "Slab", None, None, None, None, [context], units)

    footprint = [(0.0, 0.0), (LENGTH, 0.0), (LENGTH, WIDTH), (0.0, WIDTH), (0.0, 0.0)]
    profile = model.createIfcArbitraryClosedProfileDef(
        "AREA", None, model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in footprint])
    )
    slab_position = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, -THICKNESS)), z, x)
    body = model.createIfcExtrudedAreaSolid(profile, slab_position, z, THICKNESS)

    plane = model.createIfcPlane(model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, -CUT)), z, x))
    angle = math.radians(tilt)
    axis = model.createIfcDirection((0.0, -math.sin(angle), math.cos(angle)))
    position = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, -CUT - 16.0)), axis, x)
    boundary = [(0.0, inset), (LENGTH, inset), (LENGTH, WIDTH - inset), (0.0, WIDTH - inset), (0.0, inset)]
    polygon = model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in boundary])
    half_space = model.createIfcPolygonalBoundedHalfSpace(plane, False, position, polygon)

    clipping = model.createIfcBooleanClippingResult("DIFFERENCE", body, half_space)
    representation = model.createIfcShapeRepresentation(context, "Body", "Clipping", [clipping])
    slab = model.createIfcSlab(
        ifcopenshell.guid.new(),
        None,
        "Slab",
        None,
        None,
        model.createIfcLocalPlacement(None, world),
        model.createIfcProductDefinitionShape(None, None, [representation]),
        None,
        "FLOOR",
    )
    return model, slab


def faces_per_edge(geometry):
    vertices = np.round(ifcopenshell.util.shape.get_vertices(geometry), 8)
    _, indices = np.unique(vertices, axis=0, return_inverse=True)
    faces = indices[ifcopenshell.util.shape.get_faces(geometry)]
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    return counts


def flat_cut_area():
    return 2.0 * (LENGTH * WIDTH + (LENGTH + WIDTH) * (THICKNESS - CUT)) / 1e6


def flat_cut_volume():
    return LENGTH * WIDTH * (THICKNESS - CUT) / 1e9


@pytest.mark.parametrize("tilt", [0.35, 0.1])
def test_tilted_half_space_reports_the_glued_sliver_347(tilt):
    # The wedge between the tilted lateral face and the slab side is at most 0.3 mm thick.
    # OCCT merges its base onto the edge of the slab and returns it as a separate solid
    # sharing that edge, which the mesh shows as an edge with four faces. By default the
    # result is kept as it is; its volume is still that of the lowered slab.
    model, slab = lowered_slab(tilt)
    geometry = ifcopenshell.geom.create_shape(
        ifcopenshell.geom.settings(), slab, geometry_library="opencascade"
    ).geometry
    counts = faces_per_edge(geometry)
    assert counts.max() == 4
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(flat_cut_volume(), rel=1e-3)


@pytest.mark.parametrize("tilt", [0.35, 0.1])
def test_eliminate_slivers_removes_the_glued_sliver_347(tilt):
    model, slab = lowered_slab(tilt)
    settings = ifcopenshell.geom.settings()
    settings.set("eliminate-slivers", True)
    geometry = ifcopenshell.geom.create_shape(settings, slab, geometry_library="opencascade").geometry
    assert np.all(faces_per_edge(geometry) == 2)
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(flat_cut_volume(), rel=1e-3)
    assert ifcopenshell.util.shape.get_area(geometry) == pytest.approx(flat_cut_area(), rel=1e-3)


def test_eliminate_slivers_keeps_the_ledge():
    # With the lateral faces parallel to the sides, 0.2 mm inside them, the two ledges
    # along the long sides are real geometry attached to the body and must stay.
    model, slab = lowered_slab(0.0, inset=0.2)
    settings = ifcopenshell.geom.settings()
    settings.set("eliminate-slivers", True)
    geometry = ifcopenshell.geom.create_shape(settings, slab, geometry_library="opencascade").geometry
    assert np.all(faces_per_edge(geometry) == 2)
    # The inner faces of the ledges, and the long sides back at their full height.
    ledge_faces = 4.0 * LENGTH * CUT / 1e6
    assert ifcopenshell.util.shape.get_area(geometry) == pytest.approx(flat_cut_area() + ledge_faces, rel=1e-3)
