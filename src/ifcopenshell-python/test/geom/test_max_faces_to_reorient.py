# This file was generated with the assistance of an AI coding tool.

"""max-faces-to-reorient bounds the face sets that reorient-shells orients in OpenCASCADE."""

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.geom

pytestmark = pytest.mark.skipif(
    not ifcopenshell.geom.has_geometry_library("opencascade"), reason="opencascade kernel is unavailable"
)

CUBE_POINTS = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
# Counter-clockwise seen from outside, except for the top (second) face.
CUBE_FACES = [(0, 3, 2, 1), (4, 7, 6, 5), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

ORIENTED = 1.0
# The top face counts against the volume instead of towards it.
AS_AUTHORED = 1.0 / 3.0


def signed_volume(reorient_shells, max_faces_to_reorient=None):
    model = ifcopenshell.file(schema="IFC4")
    face_set = model.createIfcPolygonalFaceSet(
        model.createIfcCartesianPointList3D([tuple(float(c) for c in p) for p in CUBE_POINTS]),
        None,
        [model.createIfcIndexedPolygonalFace([v + 1 for v in face]) for face in CUBE_FACES],
        None,
    )
    settings = ifcopenshell.geom.settings()
    settings.set("weld-vertices", True)
    settings.set("reorient-shells", reorient_shells)
    if max_faces_to_reorient is not None:
        settings.set("max-faces-to-reorient", max_faces_to_reorient)
    ifcopenshell.get_log()
    geometry = ifcopenshell.geom.create_shape(settings, face_set, geometry_library="opencascade")
    log = ifcopenshell.get_log()
    vertices = np.array(geometry.verts).reshape(-1, 3)
    triangles = np.array(geometry.faces).reshape(-1, 3)
    a, b, c = vertices[triangles].transpose(1, 0, 2)
    return np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6, log


def test_unlimited_by_default():
    assert ifcopenshell.geom.settings().get("max-faces-to-reorient") == 0
    volume, log = signed_volume(True)
    assert volume == pytest.approx(ORIENTED)
    assert "max-faces-to-reorient" not in log


@pytest.mark.parametrize("limit", [0, 6, 7])
def test_face_set_within_the_limit_is_oriented(limit):
    volume, log = signed_volume(True, limit)
    assert volume == pytest.approx(ORIENTED)
    assert "max-faces-to-reorient" not in log


@pytest.mark.parametrize("limit", [1, 5])
def test_face_set_over_the_limit_is_left_as_authored(limit):
    volume, log = signed_volume(True, limit)
    assert volume == pytest.approx(AS_AUTHORED)
    assert "Not orienting 6 faces, more than max-faces-to-reorient" in log
    # The same as without reorient-shells
    assert signed_volume(False)[0] == pytest.approx(AS_AUTHORED)


def test_limit_is_not_reported_without_reorient_shells():
    volume, log = signed_volume(False, 1)
    assert volume == pytest.approx(AS_AUTHORED)
    assert "max-faces-to-reorient" not in log
