# This file was generated with the assistance of an AI coding tool.

import math
from pathlib import Path

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.shape


@pytest.mark.parametrize("hollow", [False, True], ids=["solid", "hollow"])
@pytest.mark.parametrize("path", ["circle", "polyline"])
def test_closed_swept_disk_has_no_seam_caps(path, hollow):
    model = ifcopenshell.file(schema="IFC4")
    if path == "circle":
        placement = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0)))
        directrix = model.createIfcCircle(placement, 4.0)
        length = 8.0 * math.pi
    else:
        points = [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (4.0, 3.0, 0.0), (0.0, 3.0, 0.0), (0.0, 0.0, 0.0)]
        directrix = model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in points])
        length = 14.0
    solid = model.createIfcSweptDiskSolid(directrix, 0.4, 0.2 if hollow else None, None, None)
    settings = ifcopenshell.geom.settings()
    settings.set("mesher-linear-deflection", 0.001)
    settings.set("mesher-angular-deflection", 0.05)
    geometry = ifcopenshell.geom.create_shape(settings, solid, geometry_library="opencascade")
    assert ifcopenshell.util.shape.get_area(geometry) == pytest.approx(
        2.0 * math.pi * (0.6 if hollow else 0.4) * length, rel=0.002
    )
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(
        math.pi * (0.12 if hollow else 0.16) * length, rel=0.002
    )
    # Coincident seam caps would give their boundary edges more than two incident faces.
    vertices = np.round(ifcopenshell.util.shape.get_vertices(geometry), 8)
    _, indices = np.unique(vertices, axis=0, return_inverse=True)
    faces = indices[ifcopenshell.util.shape.get_faces(geometry)]
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    assert np.all(counts == 2)


@pytest.mark.parametrize("axis", [0, 2], ids=["x", "z"])
@pytest.mark.parametrize("reverse", [False, True], ids=["forward", "reverse"])
@pytest.mark.parametrize("offset", [0.0, 10.0], ids=["origin", "translated"])
@pytest.mark.parametrize("kernel", ["opencascade", "cgal", "cgal-simple", "manifold"])
def test_swept_disk_volume_9571(axis, reverse, offset, kernel):
    if not ifcopenshell.geom.has_geometry_library(kernel):
        pytest.skip(f"{kernel} geometry kernel is unavailable")
    # https://github.com/IfcOpenShell/IfcOpenShell/issues/9571
    model = ifcopenshell.file(schema="IFC4")
    placement = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    context = model.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, placement, None)
    units = model.createIfcUnitAssignment([model.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")])
    model.createIfcProject(ifcopenshell.guid.new(), None, "Test", None, None, None, None, [context], units)
    start = [offset, offset, offset]
    end = start.copy()
    end[axis] += 1.0
    points = [start, end][::-1] if reverse else [start, end]
    directrix = model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in points])
    radius = 0.008
    solid = model.createIfcSweptDiskSolid(directrix, radius, None, None, None)
    representation = model.createIfcShapeRepresentation(context, "Body", "AdvancedSweptSolid", [solid])
    product = model.createIfcBuildingElementProxy(
        ifcopenshell.guid.new(),
        None,
        "Bar",
        None,
        None,
        model.createIfcLocalPlacement(None, placement),
        model.createIfcProductDefinitionShape(None, None, [representation]),
    )
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    if kernel != "opencascade":
        settings.set("circle-segments", 64)
    shape = ifcopenshell.geom.create_shape(settings, product, geometry_library=kernel)
    # Default tessellation underestimates this small circular section by about 1%.
    assert ifcopenshell.util.shape.get_volume(shape.geometry) == pytest.approx(math.pi * radius**2, rel=0.02)


@pytest.mark.parametrize("deflection", [1e-3, 1e-4], ids=["default", "fine"])
def test_advanced_brep_through_hole_volume_9570(deflection):
    # Preserve the reported edge loops, seam, bound orientations and SameSense values.
    path = Path(__file__).parent.parent / "fixtures/geom/advanced_brep_through_hole_9570.ifc"
    model = ifcopenshell.open(path)
    product = model.by_type("IfcBuildingElementProxy")[0]
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    settings.set("mesher-linear-deflection", deflection)
    shape = ifcopenshell.geom.create_shape(settings, product, geometry_library="opencascade")
    expected = 1.0 * 0.8 * 0.6 - math.pi * 0.15**2 * 0.6
    # Allow tessellation error, but reject the reported 12.9% excess volume.
    assert ifcopenshell.util.shape.get_volume(shape.geometry) == pytest.approx(expected, rel=0.005)


@pytest.mark.parametrize(
    "fixture",
    ["faceted_brep_distinct_duplicate_face_600.ifc", "faceted_brep_repeated_face_418.ifc"],
    ids=["distinct_loop", "same_face_twice"],
)
def test_faceted_brep_duplicate_face_is_dropped(fixture):
    # A unit cube whose closed shell lists one face twice: once as a second IfcPolyLoop with the same
    # vertices (600) and once as the same IfcFace repeated (#418). Either way exactly one copy must be built,
    # or the shell is non-manifold and boolean operations on it blow up.
    path = Path(__file__).parent.parent / "fixtures/geom" / fixture
    model = ifcopenshell.open(path)
    product = model.by_type("IfcBuildingElementProxy")[0]
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), product, geometry_library="opencascade")
    assert ifcopenshell.util.shape.get_volume(shape.geometry) == pytest.approx(1.0)
    vertices = np.round(ifcopenshell.util.shape.get_vertices(shape.geometry), 8)
    _, indices = np.unique(vertices, axis=0, return_inverse=True)
    faces = indices[ifcopenshell.util.shape.get_faces(shape.geometry)]
    assert len(faces) == 12
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    assert np.all(counts == 2)


@pytest.mark.parametrize("axis_first", [True, False], ids=["axis_first", "body_first"])
def test_create_shape_prefers_body_over_axis_9771(axis_first):
    model = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
    ifcopenshell.api.unit.assign_unit(model)
    model_context = ifcopenshell.api.context.add_context(model, context_type="Model")
    axis_context = ifcopenshell.api.context.add_context(
        model,
        context_type="Model",
        context_identifier="Axis",
        target_view="GRAPH_VIEW",
        parent=model_context,
    )
    body_context = ifcopenshell.api.context.add_context(
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model_context,
    )
    column = ifcopenshell.api.root.create_entity(model, ifc_class="IfcColumn")
    points = [model.createIfcCartesianPoint((0.0, 0.0, 0.0)), model.createIfcCartesianPoint((0.0, 0.0, 3.0))]
    axis = model.createIfcShapeRepresentation(axis_context, "Axis", "Curve3D", [model.createIfcPolyline(points)])
    body = ifcopenshell.api.geometry.add_profile_representation(
        model,
        context=body_context,
        profile=model.createIfcRectangleProfileDef("AREA", None, None, 0.3, 0.5),
        depth=3.0,
    )
    representations = [axis, body] if axis_first else [body, axis]
    column.Representation = model.createIfcProductDefinitionShape(Representations=representations)
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), column)
    assert len(shape.geometry.verts) // 3 == 8


def test_swept_disk_arc_next_to_corner_1001():
    # https://github.com/IfcOpenShell/IfcOpenShell/issues/1001
    # Test file 1001 in miniature: a straight leg, a tangent 90 degree arc, then a bar
    # leaving the arc 9 degrees off tangent. The corner next to the arc made the
    # OpenCASCADE right-corner sweep leave an open shell with a non-manifold edge.
    arc_radius, bar_radius, leg, tail, kink = 0.014, 0.004, 0.08, 0.038, math.radians(9.0)
    model = ifcopenshell.file(schema="IFC4")

    def point(x, y):
        return model.createIfcCartesianPoint((x, y, 0.0))

    centre = model.createIfcAxis2Placement3D(
        point(0.0, arc_radius), model.createIfcDirection((0.0, 0.0, 1.0)), model.createIfcDirection((1.0, 0.0, 0.0))
    )
    segments = [
        model.createIfcPolyline([point(-leg, 0.0), point(0.0, 0.0)]),
        model.createIfcTrimmedCurve(
            model.createIfcCircle(centre, arc_radius),
            [point(0.0, 0.0)],
            [point(arc_radius, arc_radius)],
            True,
            "CARTESIAN",
        ),
        model.createIfcPolyline(
            [
                point(arc_radius, arc_radius),
                point(arc_radius + tail * math.sin(kink), arc_radius + tail * math.cos(kink)),
            ]
        ),
    ]
    directrix = model.createIfcCompositeCurve(
        [model.createIfcCompositeCurveSegment("CONTINUOUS", True, segment) for segment in segments], False
    )
    solid = model.createIfcSweptDiskSolid(directrix, bar_radius, None, None, None)
    settings = ifcopenshell.geom.settings()
    settings.set("mesher-linear-deflection", 0.001)
    settings.set("mesher-angular-deflection", 0.05)
    geometry = ifcopenshell.geom.create_shape(settings, solid, geometry_library="opencascade")
    length = leg + arc_radius * math.pi / 2.0 + tail
    assert ifcopenshell.util.shape.get_area(geometry) == pytest.approx(
        2.0 * math.pi * bar_radius * length + 2.0 * math.pi * bar_radius**2, rel=0.002
    )
    assert ifcopenshell.util.shape.get_volume(geometry) == pytest.approx(math.pi * bar_radius**2 * length, rel=0.002)
    vertices = np.round(ifcopenshell.util.shape.get_vertices(geometry), 8)
    _, indices = np.unique(vertices, axis=0, return_inverse=True)
    faces = indices[ifcopenshell.util.shape.get_faces(geometry)]
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    assert np.all(counts == 2)


def center_line_solid(model, context, placement, curve, thickness):
    profile = model.createIfcCenterLineProfileDef("AREA", None, curve, thickness)
    solid = model.createIfcExtrudedAreaSolid(profile, placement, model.createIfcDirection((0.0, 0.0, 1.0)), 1.0)
    representation = model.createIfcShapeRepresentation(context, "Body", "SweptSolid", [solid])
    product = model.createIfcBuildingElementProxy(
        ifcopenshell.guid.new(),
        None,
        "Flashing",
        None,
        None,
        model.createIfcLocalPlacement(None, placement),
        model.createIfcProductDefinitionShape(None, None, [representation]),
    )
    return product


def center_line_model():
    model = ifcopenshell.file(schema="IFC4")
    placement = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    context = model.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, placement, None)
    units = model.createIfcUnitAssignment(
        [
            model.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE"),
            model.createIfcSIUnit(None, "PLANEANGLEUNIT", None, "RADIAN"),
        ]
    )
    model.createIfcProject(ifcopenshell.guid.new(), None, "Test", None, None, None, None, [context], units)
    return model, context, placement


def volume_of(product, geometry_library):
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    shape = ifcopenshell.geom.create_shape(settings, product, geometry_library=geometry_library)
    return ifcopenshell.util.shape.get_volume(shape.geometry)


@pytest.mark.parametrize(
    "points, length",
    [(((0.0, 0.0), (1.0, 0.0)), 1.0), (((0.0, 0.0), (1.0, 0.0), (1.0, 1.0)), 2.0)],
    ids=["straight", "mitered"],
)
@pytest.mark.parametrize("geometry_library", ["opencascade", "cgal"])
def test_center_line_profile_volume_2077(points, length, geometry_library):
    model, context, placement = center_line_model()
    curve = model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in points])
    product = center_line_solid(model, context, placement, curve, 0.1)
    assert volume_of(product, geometry_library) == pytest.approx(length * 0.1, rel=1e-6)


@pytest.mark.parametrize("geometry_library, tolerance", [("opencascade", 1e-3), ("cgal", 1e-2)])
def test_center_line_profile_with_an_arc_2077(geometry_library, tolerance):
    model, context, placement = center_line_model()
    circle = model.createIfcCircle(model.createIfcAxis2Placement2D(model.createIfcCartesianPoint((0.0, 0.0))), 1.0)
    trims = [model.createIfcParameterValue(0.0)], [model.createIfcParameterValue(math.pi / 2)]
    arc = model.createIfcTrimmedCurve(circle, *trims, True, "PARAMETER")
    product = center_line_solid(model, context, placement, arc, 0.1)
    assert volume_of(product, geometry_library) == pytest.approx(math.pi / 2 * 0.1, rel=tolerance)


def test_opening_face_tangent_to_wall_volume_487():
    # The door's head recess has planes tangent to the wall's outer cylinder. The cut result
    # carries the lines of contact as INTERNAL edges, which must not fail the manifold check.
    path = Path(__file__).parent.parent / "fixtures/geom/curved_wall_tangent_door_487.ifc"
    model = ifcopenshell.open(path)
    wall = model.by_type("IfcWall")[0]
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    shape = ifcopenshell.geom.create_shape(settings, wall, geometry_library="opencascade")
    # 3.96 when the door and the two slot items sharing its batch are dropped.
    assert ifcopenshell.util.shape.get_volume(shape.geometry) == pytest.approx(2.932, rel=0.005)


def test_subtraction_coincident_with_the_body_394():
    # The cutter's side faces lie on the slab's faces to within 1e-10 m. At the lowest fuzziness
    # OpenCASCADE returns the slab untouched as a valid solid; that must not count as a success.
    path = Path(__file__).parent.parent / "fixtures/geom/slab_coincident_cutter_394.ifc"
    model = ifcopenshell.open(path)
    slab = model.by_type("IfcSlab")[0]
    settings = ifcopenshell.geom.settings()
    shape = ifcopenshell.geom.create_shape(settings, slab, geometry_library="opencascade")
    # 6.3882 is the uncut 300 x 3600 x 5915 box; Tekla's authored volume is 5.79505.
    assert ifcopenshell.util.shape.get_volume(shape.geometry) == pytest.approx(5.795, rel=0.001)


@pytest.mark.parametrize("end", [6.28318977355957, 2 * math.pi - 1e-6], ids=["past_two_pi", "short_of_two_pi"])
def test_full_turn_trimmed_circle_profile_744(end):
    # Cadmatic writes every circle of a profile as an IfcTrimmedCurve from parameter 0 to a single precision 2*pi,
    # 4.5e-6 rad past a full turn. A span that close to a full turn is the closed circle: taken as an open arc its
    # ends lie a micrometre apart, and closing that gap rebuilt the circle through coincident points and failed.
    model = ifcopenshell.file(schema="IFC2X3")
    placement = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    context = model.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, placement, None)
    units = model.createIfcUnitAssignment(
        [
            model.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE"),
            model.createIfcSIUnit(None, "PLANEANGLEUNIT", None, "RADIAN"),
        ]
    )
    model.createIfcProject(ifcopenshell.guid.new(), None, "Test", None, None, None, None, [context], units)
    circle = model.createIfcCircle(model.createIfcAxis2Placement2D(model.createIfcCartesianPoint((0.0, 0.0))), 222.5)
    trimmed = model.createIfcTrimmedCurve(
        circle, [model.createIfcParameterValue(0.0)], [model.createIfcParameterValue(end)], True, "PARAMETER"
    )
    segment = model.createIfcCompositeCurveSegment("CONTINUOUS", True, trimmed)
    profile = model.createIfcArbitraryClosedProfileDef("AREA", None, model.createIfcCompositeCurve([segment], False))
    solid = model.createIfcExtrudedAreaSolid(profile, placement, model.createIfcDirection((0.0, 0.0, 1.0)), 10.0)
    representation = model.createIfcShapeRepresentation(context, "Body", "SweptSolid", [solid])
    product = model.createIfcBuildingElementProxy(
        ifcopenshell.guid.new(),
        None,
        "Flange",
        None,
        None,
        model.createIfcLocalPlacement(None, placement),
        model.createIfcProductDefinitionShape(None, None, [representation]),
    )
    assert volume_of(product, "opencascade") == pytest.approx(math.pi * 0.2225**2 * 0.01, rel=5e-3)
