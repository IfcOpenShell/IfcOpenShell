# This file was generated with the assistance of an AI coding tool.
import io
import math
from typing import cast

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.shape


@pytest.mark.parametrize("geometry_library", ["opencascade", "cgal-simple"])
@pytest.mark.parametrize("offset", [0.0, 10.0], ids=["origin", "translated"])
@pytest.mark.parametrize("hollow", [True, False], ids=["hollow", "solid"])
@pytest.mark.parametrize("directrix_kind", ["forward_arc", "reversed_arc", "reversed_arc_then_line"])
def test_swept_disk_reversed_arc_volume_10387(directrix_kind, hollow, offset, geometry_library, request):
    # https://github.com/IfcOpenShell/IfcOpenShell/issues/10387
    model = ifcopenshell.file(schema="IFC4")
    units = model.createIfcUnitAssignment(
        [
            model.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE"),
            model.createIfcSIUnit(None, "PLANEANGLEUNIT", None, "RADIAN"),
        ]
    )
    model.createIfcProject(ifcopenshell.guid.new(), UnitsInContext=units)
    placement = model.createIfcAxis2Placement3D(model.createIfcCartesianPoint((offset, offset, offset)))
    circle = model.createIfcCircle(placement, 1.0)
    trim1 = [model.createIfcParameterValue(0.0)]
    trim2 = [model.createIfcParameterValue(math.pi / 2)]
    forward_arc = model.createIfcTrimmedCurve(circle, trim1, trim2, True, "PARAMETER")
    path_length = math.pi / 2
    if directrix_kind == "forward_arc":
        directrix = forward_arc
    elif directrix_kind == "reversed_arc":
        directrix = model.createIfcTrimmedCurve(circle, trim2, trim1, False, "PARAMETER")
    else:
        line = model.createIfcPolyline(
            [model.createIfcCartesianPoint((offset + 1.0, offset + y, offset)) for y in (0.0, -1.0)]
        )
        directrix = model.createIfcCompositeCurve(
            [
                model.createIfcCompositeCurveSegment("CONTINUOUS", False, forward_arc),
                model.createIfcCompositeCurveSegment("CONTINUOUS", True, line),
            ],
            False,
        )
        path_length += 1.0
    solid = model.createIfcSweptDiskSolid(directrix, 0.05, 0.03 if hollow else None, None, None)
    settings = ifcopenshell.geom.settings()
    if geometry_library == "cgal-simple":
        settings.set("circle-segments", 64)
    geometry = cast(
        ifcopenshell.ifcopenshell_wrapper.triangulation,
        ifcopenshell.geom.create_shape(settings, solid, geometry_library=geometry_library),
    )
    volume = ifcopenshell.util.shape.get_volume(geometry)
    expected = math.pi * (0.05**2 - (0.03**2 if hollow else 0.0)) * path_length

    # with open(f"{request.node.name.replace('[', '-').replace(']', '')}.obj", "w") as f:
    with io.StringIO() as f:
        vertex_offset = 0
        for vertex in np.reshape(geometry.verts, (-1, 3)):
            print("v", *vertex, file=f)
        for face in np.reshape(geometry.faces, (-1, 3)):
            print("f", *(idx + 1 + vertex_offset for idx in face), file=f)

    # Allow for tessellation error in the circular section and directrix.
    assert volume == pytest.approx(expected, rel=0.02)
