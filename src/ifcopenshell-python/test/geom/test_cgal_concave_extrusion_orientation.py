# This file was generated with the assistance of an AI coding tool.

"""An extruded profile must come out wound outwards whichever vertex its
outline starts at and whatever corner it starts on.

The CGAL kernels used to orient the extrusion's polygonal mesh before
triangulating it. CGAL's orientation test needs triangles: on a polygonal cap
it judged the whole solid by a single corner, and turned it inside out when
that corner was reflex or collinear.

https://github.com/IfcOpenShell/IfcOpenShell/issues/6665
"""

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.geom

# A room outline from a real model (mm): counter-clockwise and concave, with
# its first vertex on a reflex corner.
ROOM = [
    (13966.925, 4383.288),
    (21119.989, 4383.288),
    (21119.989, 23015.042),
    (29893.692, 21468.001),
    (35554.623, 53572.734),
    (7366.621, 58543.039),
    (5237.153, 44199.787),
    (-1969.371, 30145.385),
    (-7333.609, 22632.973),
    (-12486.719, 20780.267),
    (-15142.579, 18648.288),
    (-17011.453, 16207.107),
    (-18613.751, 12158.101),
    (-18898.327, 8477.315),
    (-17350.983, -139.676),
    (-17392.586, -3369.332),
    (-36751.551, -45460.891),
    (-39823.453, -50250.413),
    (-41117.28, -53000.94),
    (-19234.961, -56859.383),
    (-1996.492, -19891.367),
    (7937.082, -24523.469),
    (8244.764, -26267.648),
    (17732.606, -24594.686),
    (17457.334, -23033.54),
    (18846.605, -23278.506),
]
# An L shape, counter-clockwise; its reflex corner is vertex 3.
L_SHAPE = [(0.0, 0.0), (10000.0, 0.0), (10000.0, 4000.0), (6000.0, 4000.0), (6000.0, 8000.0), (0.0, 8000.0)]
# A rectangle from a real model whose outline starts on a straight edge, so
# its first vertex is a collinear corner.
RECTANGLE_WITH_COLLINEAR_START = [
    (0.0, 1278.184),
    (0.0, 0.0),
    (1850.394, 0.0),
    (1850.394, 1332.24),
    (0.0, 1332.24),
]
HEIGHT = 4500.0

LIBRARIES = ["cgal-simple", "cgal", "opencascade", "hybrid-cgal-simple-opencascade"]


def signed_area(profile):
    p = np.asarray(profile)
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def extruded_volume(profile, library, clockwise=False):
    if clockwise:
        profile = list(reversed(profile))
    f = ifcopenshell.file(schema="IFC4")
    points = [f.createIfcCartesianPoint(p) for p in profile]
    area = f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline(points + [points[0]]))
    position = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    solid = f.createIfcExtrudedAreaSolid(area, position, f.createIfcDirection((0.0, 0.0, 1.0)), HEIGHT)
    settings = ifcopenshell.geom.settings()
    settings.set("weld-vertices", True)
    shape = ifcopenshell.geom.create_shape(settings, solid, geometry_library=library)
    verts = np.asarray(shape.verts).reshape(-1, 3)
    tri = verts[np.asarray(shape.faces).reshape(-1, 3)]
    return float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


def require(library):
    kernels = ("cgal-simple", "opencascade") if library.startswith("hybrid-") else (library,)
    for kernel in kernels:
        if not ifcopenshell.geom.has_geometry_library(kernel):
            pytest.skip(f"{kernel} geometry kernel is unavailable")


@pytest.mark.parametrize("clockwise", [False, True], ids=["ccw", "cw"])
@pytest.mark.parametrize("library", LIBRARIES)
def test_room_outline_extrudes_outwards(library, clockwise):
    require(library)
    expected = abs(signed_area(ROOM)) * HEIGHT
    assert extruded_volume(ROOM, library, clockwise) == pytest.approx(expected, rel=1e-6)


@pytest.mark.parametrize("clockwise", [False, True], ids=["ccw", "cw"])
@pytest.mark.parametrize("library", LIBRARIES)
def test_collinear_start_vertex_extrudes_outwards(library, clockwise):
    require(library)
    expected = abs(signed_area(RECTANGLE_WITH_COLLINEAR_START)) * HEIGHT
    assert extruded_volume(RECTANGLE_WITH_COLLINEAR_START, library, clockwise) == pytest.approx(expected, rel=1e-6)


@pytest.mark.parametrize("start", range(len(L_SHAPE)))
@pytest.mark.parametrize("library", LIBRARIES)
def test_l_shape_extrudes_outwards_from_every_start_vertex(library, start):
    require(library)
    profile = L_SHAPE[start:] + L_SHAPE[:start]
    expected = abs(signed_area(L_SHAPE)) * HEIGHT
    assert extruded_volume(profile, library) == pytest.approx(expected, rel=1e-6)
