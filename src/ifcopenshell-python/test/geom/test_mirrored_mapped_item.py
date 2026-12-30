# This file was generated with the assistance of an AI coding tool.

"""A mirroring IfcMappedItem must not turn its geometry inside out.

https://github.com/IfcOpenShell/IfcOpenShell/issues/806
"""

import numpy as np
import pytest

import ifcopenshell.api.context
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.geom

# An L-shaped room, so the volume is not that of its bounding box.
PROFILE = [(0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (6.0, 4.0), (6.0, 8.0), (0.0, 8.0)]
HEIGHT = 4.5
VOLUME = (10.0 * 4.0 + 6.0 * 4.0) * HEIGHT

LIBRARIES = ["opencascade", "cgal", "cgal-simple", "hybrid-cgal-simple-opencascade", "manifold"]

# (Axis1, Axis2, Axis3, Scale, Scale2, Scale3) of the mapping target; the first is not a mirror.
# Scale3 defaults to Scale, so the last one reflects all three axes.
TARGETS = {
    "identity": (None, None, None, None, None, None),
    "mirror-x": ((-1.0, 0.0, 0.0), None, None, None, None, None),
    "mirror-y-by-scale": (None, None, None, 1.0, -1.0, None),
    "mirror-xyz-by-scale": (None, None, None, -1.0, -1.0, None),
}


def make_space(target, item_kind):
    f = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    origin = lambda: f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))

    points = [f.createIfcCartesianPoint(p) for p in PROFILE]
    if item_kind == "extrusion":
        profile = f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline(points + [points[0]]))
        item = f.createIfcExtrudedAreaSolid(profile, origin(), f.createIfcDirection((0.0, 0.0, 1.0)), HEIGHT)
        rep_type = "SweptSolid"
    else:
        # The same prism as a faceted brep, every face wound outwards.
        n = len(PROFILE)
        bottom = [f.createIfcCartesianPoint((x, y, 0.0)) for x, y in PROFILE]
        top = [f.createIfcCartesianPoint((x, y, HEIGHT)) for x, y in PROFILE]
        loops = [list(reversed(bottom)), top] + [
            [bottom[i], bottom[(i + 1) % n], top[(i + 1) % n], top[i]] for i in range(n)
        ]
        faces = [f.createIfcFace([f.createIfcFaceOuterBound(f.createIfcPolyLoop(loop), True)]) for loop in loops]
        item = f.createIfcFacetedBrep(f.createIfcClosedShell(faces))
        rep_type = "Brep"

    source = f.createIfcShapeRepresentation(body, "Body", rep_type, [item])
    representation_map = f.createIfcRepresentationMap(origin(), source)
    axis1, axis2, axis3, scale, scale2, scale3 = target
    o = f.createIfcCartesianPoint((0.0, 0.0, 0.0))
    d = lambda v: f.createIfcDirection(v) if v else None
    if scale2 is not None or scale3 is not None:
        operator = f.createIfcCartesianTransformationOperator3DnonUniform(
            d(axis1), d(axis2), o, scale, d(axis3), scale2, scale3
        )
    else:
        operator = f.createIfcCartesianTransformationOperator3D(d(axis1), d(axis2), o, scale, d(axis3))
    mapped = f.createIfcMappedItem(representation_map, operator)

    space = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace")
    space.ObjectPlacement = f.createIfcLocalPlacement(None, origin())
    space.Representation = f.createIfcProductDefinitionShape(
        None, None, [f.createIfcShapeRepresentation(body, "Body", "MappedRepresentation", [mapped])]
    )
    return f, space


def signed_volume(shape):
    verts = np.asarray(shape.geometry.verts).reshape(-1, 3)
    m = np.asarray(shape.transformation.matrix).reshape(4, 4).T
    verts = verts @ m[:3, :3].T + m[:3, 3]
    tri = verts[np.asarray(shape.geometry.faces).reshape(-1, 3)]
    return float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


@pytest.mark.parametrize("reorient_shells", [False, True], ids=["plain", "reorient-shells"])
@pytest.mark.parametrize("item_kind", ["extrusion", "brep"])
@pytest.mark.parametrize("target", list(TARGETS))
@pytest.mark.parametrize("library", LIBRARIES)
def test_mirrored_mapped_item_points_outwards(library, target, item_kind, reorient_shells):
    kernels = ("cgal-simple", "opencascade") if library.startswith("hybrid-") else (library,)
    for kernel in kernels:
        if not ifcopenshell.geom.has_geometry_library(kernel):
            pytest.skip(f"{kernel} geometry kernel is unavailable")
    f, space = make_space(TARGETS[target], item_kind)
    settings = ifcopenshell.geom.settings()
    settings.set("weld-vertices", True)
    settings.set("reorient-shells", reorient_shells)
    shape = ifcopenshell.geom.create_shape(settings, space, geometry_library=library)
    assert signed_volume(shape) == pytest.approx(VOLUME, rel=1e-6)


@pytest.mark.parametrize("target", list(TARGETS))
def test_mirrored_mapped_item_normals_agree_with_winding(target):
    # Without welding, OpenCASCADE emits per-vertex normals; they must face
    # the same way as the triangles they belong to.
    if not ifcopenshell.geom.has_geometry_library("opencascade"):
        pytest.skip("opencascade geometry kernel is unavailable")
    f, space = make_space(TARGETS[target], "extrusion")
    settings = ifcopenshell.geom.settings()
    settings.set("weld-vertices", False)
    shape = ifcopenshell.geom.create_shape(settings, space, geometry_library="opencascade")
    verts = np.asarray(shape.geometry.verts).reshape(-1, 3)
    normals = np.asarray(shape.geometry.normals).reshape(-1, 3)
    faces = np.asarray(shape.geometry.faces).reshape(-1, 3)
    winding = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
    agree = np.einsum("ij,ij->i", winding, normals[faces].mean(axis=1)) > 0
    assert agree.all()
    assert signed_volume(shape) == pytest.approx(VOLUME, rel=1e-6)
