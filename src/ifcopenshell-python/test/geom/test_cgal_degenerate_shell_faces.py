# This file was generated with the assistance of an AI coding tool.

"""A face without area must not make the CGAL kernel give up on a shell.

In a hybrid kernel every kernel but the last fails a shell when one of its faces
cannot be converted, so that the next kernel gets to try. A face that encloses
no area is not such a failure: nothing is lost by leaving it out, which is what
the OpenCASCADE kernel does with them.
"""

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.geom

CUBE_POINTS = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
# Counter-clockwise seen from outside.
CUBE_FACES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

# Faces without area: the loop only goes back over its own points, A, B, C, B.
SPIKE = [(0, 0, 0), (0.5, 0, 0), (1, 0, 0), (0.5, 0, 0)]
# The same with B off the line from A to C, as on a tessellated curved surface.
BENT_SPIKE = [(0, 0, 0), (0.5, 0, 0.1), (1, 0, 0), (0.5, 0, 0.1)]
# Two triangles that meet in a point. The loop passes through that point twice,
# which the CGAL kernel does not convert, but the face does have an area.
BOW_TIE = [(0, 0, 1), (0.4, 0, 1), (0.5, 0.5, 1), (0.6, 1, 1), (1, 1, 1), (0.5, 0.5, 1)]

CGAL_FIRST = ["hybrid-cgal-simple-opencascade", "hybrid-cgal-opencascade"]
ALL = ["cgal-simple", "cgal", "opencascade"] + CGAL_FIRST


def kernels(libraries):
    def available(library):
        parts = library.removeprefix("hybrid-").replace("-opencascade", " opencascade").split()
        return all(ifcopenshell.geom.has_geometry_library(part) for part in parts)

    return [
        pytest.param(
            library, marks=pytest.mark.skipif(not available(library), reason=f"{library} kernel is unavailable")
        )
        for library in libraries
    ]


def convert(extra_face, library):
    """A unit cube as a surface model, with one more face added to its face set."""
    model = ifcopenshell.file(schema="IFC4")

    def face(points):
        # Every corner is its own instance, as exporters write them.
        loop = model.createIfcPolyLoop([model.createIfcCartesianPoint([float(c) for c in p]) for p in points])
        return model.createIfcFace([model.createIfcFaceOuterBound(loop, True)])

    faces = [face([CUBE_POINTS[i] for i in f]) for f in CUBE_FACES] + [face(extra_face)]
    item = model.createIfcFaceBasedSurfaceModel([model.createIfcConnectedFaceSet(faces)])

    settings = ifcopenshell.geom.settings()
    settings.set("weld-vertices", True)
    ifcopenshell.get_log()
    geometry = ifcopenshell.geom.create_shape(settings, item, geometry_library=library)
    log = ifcopenshell.get_log()
    vertices = np.array(geometry.verts).reshape(-1, 3)
    triangles = np.array(geometry.faces).reshape(-1, 3)
    return vertices, triangles, log


def area(vertices, triangles):
    a, b, c = vertices[triangles].transpose(1, 0, 2)
    return np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2


@pytest.mark.parametrize("face", [SPIKE, BENT_SPIKE], ids=["spike", "bent-spike"])
@pytest.mark.parametrize("library", kernels(ALL))
def test_face_without_area_is_left_out(library, face):
    vertices, triangles, _ = convert(face, library)
    assert area(vertices, triangles) == pytest.approx(6.0)
    assert vertices.min(axis=0) == pytest.approx((0, 0, 0))
    assert vertices.max(axis=0) == pytest.approx((1, 1, 1))


@pytest.mark.parametrize("face", [SPIKE, BENT_SPIKE], ids=["spike", "bent-spike"])
@pytest.mark.parametrize("library", kernels(CGAL_FIRST))
def test_face_without_area_does_not_fail_the_cgal_shell(library, face):
    _, _, log = convert(face, library)
    assert "Failed to convert face" not in log
    assert len([line for line in log.splitlines() if "Degenerate face" in line]) == 1, log


@pytest.mark.parametrize("library", kernels(CGAL_FIRST))
def test_unconvertible_face_with_area_still_fails_the_cgal_shell(library):
    # The top of the cube is covered twice here, by the bow tie on top of it.
    vertices, triangles, log = convert(BOW_TIE, library)
    assert "Failed to convert face" in log
    assert "Degenerate face" not in log
    assert area(vertices, triangles) > 6.0
