# This file was generated with the assistance of an AI coding tool.
import collections

import numpy as np

import ifcopenshell
import ifcopenshell.geom


def boundary_edges(geometry):
    faces = np.array(geometry.faces).reshape(-1, 3)
    count = collections.Counter()
    for a, b, c in faces:
        for p, q in ((a, b), (b, c), (c, a)):
            count[(min(p, q), max(p, q))] += 1
    return sum(1 for n in count.values() if n == 1)


def test_boolean_result_faces_with_different_locations_share_vertices():
    # A slab extruded from x=8959.84 towards -x through a placement whose axes carry
    # 1e-22 off-axis noise, as exported by Tekla in 1076--beam--missingSubtraction.ifc.
    # After the cut, the untouched faces keep that placement as their location while
    # the rebuilt faces are in place, so shared nodes come out a few ulps apart.
    model = ifcopenshell.file(schema="IFC4")
    origin = model.createIfcCartesianPoint((0.0, 0.0, 0.0))
    context = model.createIfcGeometricRepresentationContext(
        None, "Model", 3, 1e-5, model.createIfcAxis2Placement3D(origin), None
    )
    units = model.createIfcUnitAssignment([model.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")])
    model.createIfcProject(ifcopenshell.guid.new(), None, "Test", None, None, None, None, [context], units)
    point = lambda *c: model.createIfcCartesianPoint([float(x) for x in c])
    direction = lambda *c: model.createIfcDirection([float(x) for x in c])
    eps = 2.11758236813575e-22
    slab = model.createIfcExtrudedAreaSolid(
        model.createIfcRectangleProfileDef("AREA", None, model.createIfcAxis2Placement2D(point(0, 0)), 1200.0, 265.0),
        model.createIfcAxis2Placement3D(point(8959.84, 0, 0), direction(-1, eps, 0), direction(-eps, -1, 0)),
        direction(0, 0, 1),
        8959.84,
    )
    notch = model.createIfcExtrudedAreaSolid(
        model.createIfcArbitraryClosedProfileDef(
            "AREA",
            None,
            model.createIfcPolyline(
                [point(0, 0), point(404.576, 0), point(404.576, 2024.838), point(0.078, 2024.838), point(0, 0)]
            ),
        ),
        model.createIfcAxis2Placement3D(point(2024.837, 600.077, 135), direction(0, 0, -1), direction(-eps, -1, 0)),
        direction(0, 0, 1),
        270.0,
    )
    item = model.createIfcBooleanResult("DIFFERENCE", slab, notch)

    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), item)

    verts = np.array(shape.verts).reshape(-1, 3)
    assert len(verts) == len({tuple(np.round(v, 9)) for v in verts})
    assert boundary_edges(shape) == 0
