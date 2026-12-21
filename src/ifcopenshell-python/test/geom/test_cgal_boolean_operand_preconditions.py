# This file was generated with the assistance of an AI coding tool.

"""Openings the CGAL kernel cannot subtract must be skipped, not crash it.

CGAL's Nef_polyhedron_3 is only defined for an oriented closed 2-manifold and
does not check its input; in a release build an open, non-manifold or
self-intersecting mesh brings the process down inside the Nef code. The kernel
tried corefinement first, which rejects exactly those meshes, and then re-ran
the whole operation with Nef on the operands that had just failed the check.
"""

import pytest

import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.template
import ifcopenshell.util.shape

# A 4 m long, 0.3 m thick, 3 m high wall along X.
WALL_VOLUME = 4.0 * 0.3 * 3.0
# The one opening every variant can subtract: a 1 m x 1 m box through the wall.
BOX_OPENING_VOLUME = 1.0 * 0.3 * 1.0


def build_wall(bad_opening):
    model = ifcopenshell.template.create()
    history = model.by_type("IfcOwnerHistory")[0]
    context = model.by_type("IfcGeometricRepresentationContext")[0]

    def point(*coords):
        return model.createIfcCartesianPoint([float(c) for c in coords])

    def direction(*coords):
        return model.createIfcDirection([float(c) for c in coords])

    def placement(relative_to=None):
        return model.createIfcLocalPlacement(relative_to, model.createIfcAxis2Placement3D(point(0, 0, 0)))

    def extrusion(x0, y0, x1, y1, z0, height):
        outline = [point(x0, y0), point(x1, y0), point(x1, y1), point(x0, y1), point(x0, y0)]
        profile = model.createIfcArbitraryClosedProfileDef("AREA", None, model.createIfcPolyline(outline))
        position = model.createIfcAxis2Placement3D(point(0, 0, z0))
        return model.createIfcExtrudedAreaSolid(profile, position, direction(0, 0, 1), height)

    def face(*coords):
        loop = model.createIfcPolyLoop([point(*c) for c in coords])
        return model.createIfcFace([model.createIfcFaceOuterBound(loop, True)])

    def product(ifc_class, item, relative_to=None):
        representation = model.createIfcShapeRepresentation(context, "Body", "Brep", [item])
        shape = model.createIfcProductDefinitionShape(None, None, [representation])
        return model.create_entity(
            ifc_class,
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=history,
            ObjectPlacement=placement(relative_to),
            Representation=shape,
        )

    wall = product("IfcWall", extrusion(0.0, 0.0, 4.0, 0.3, 0.0, 3.0))
    openings = [extrusion(0.5, -0.1, 1.5, 0.4, 1.0, 1.0), bad_opening(model, face)]
    for item in openings:
        opening = product("IfcOpeningElement", item, wall.ObjectPlacement)
        model.createIfcRelVoidsElement(ifcopenshell.guid.new(), history, None, None, wall, opening)
    return model, wall


def open_box(model, face):
    """Five faces of a box crossing the wall: a surface without a volume."""
    x0, x1, y0, y1, z0, z1 = 2.0, 3.0, -0.1, 0.4, 1.0, 2.0
    faces = [
        face((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)),
        face((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
        face((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
        face((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
        face((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
    ]
    return model.createIfcFaceBasedSurfaceModel([model.createIfcConnectedFaceSet(faces)])


def bowtie_prism(model, face):
    """A closed brep whose outline crosses itself, so its sides intersect."""
    outline = [(3.2, -0.1), (3.8, 0.4), (3.8, -0.1), (3.2, 0.4)]
    z0, z1 = 1.0, 2.0
    faces = [face(*[(x, y, z0) for x, y in reversed(outline)]), face(*[(x, y, z1) for x, y in outline])]
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        faces.append(face((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)))
    return model.createIfcFacetedBrep(model.createIfcClosedShell(faces))


@pytest.mark.parametrize("bad_opening", [open_box, bowtie_prism])
def test_cgal_skips_opening_it_cannot_subtract(bad_opening):
    if not ifcopenshell.geom.has_geometry_library("cgal"):
        pytest.skip("cgal geometry kernel is unavailable")
    model, wall = build_wall(bad_opening)
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall, geometry_library="cgal")
    volume = ifcopenshell.util.shape.get_volume(shape.geometry)
    assert volume == pytest.approx(WALL_VOLUME - BOX_OPENING_VOLUME, abs=1e-3)
