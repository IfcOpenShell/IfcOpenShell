# This file was generated with the assistance of an AI coding tool.
# 300x120x12 mm plates, each cut by a d60 hole and a half-space end cut at x=45.
# In the first two the hole edge is exactly tangent to the cut plane; the third keeps 1 mm of material
# between them as a control.
import math

import pytest

import ifcopenshell
import ifcopenshell.api as api
import ifcopenshell.geom


@pytest.mark.parametrize(
    "name, y, offset, bevel",
    [
        ("Rectangular plate, hole tangent to the end cut", 0, 0.0, False),
        ("Bevelled plate, hole tangent to the end cut", 200, 0.0, True),
        ("Bevelled plate, hole 1 mm from the end cut (control)", 400, 1.0, True),
    ],
)
def test_plate(name, y, offset, bevel):
    R, T, L, W, CUT = 30.0, 12.0, 300.0, 120.0, 45.0
    BEVEL = 40.0  # the bevelled far edge keeps the solid out of the kernel's 2D boolean shortcut

    f = api.run("project.create_file", version="IFC4")
    project = api.run("root.create_entity", f, ifc_class="IfcProject", name="Hole tangent to an end cut")
    api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = api.run("context.add_context", f, context_type="Model")
    model.Precision = 1e-5
    body = api.run(
        "context.add_context",
        f,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model,
    )
    site = api.run("root.create_entity", f, ifc_class="IfcSite", name="Site")
    api.run("aggregate.assign_object", f, products=[site], relating_object=project)

    P = lambda *c: f.createIfcCartesianPoint([float(x) for x in c])
    D = lambda *c: f.createIfcDirection([float(x) for x in c])

    product = api.run("root.create_entity", f, ifc_class="IfcPlate", name=name)
    api.run("spatial.assign_container", f, products=[product], relating_structure=site)
    api.run(
        "geometry.edit_object_placement",
        f,
        product=product,
        matrix=[[1, 0, 0, 0], [0, 1, 0, y / 1000], [0, 0, 1, 0], [0, 0, 0, 1]],
    )
    if bevel:
        profile = f.createIfcArbitraryClosedProfileDef(
            "AREA", None, f.createIfcPolyline([P(0, 0), P(L, 0), P(L - BEVEL, W), P(0, W), P(0, 0)])
        )
    else:
        profile = f.createIfcRectangleProfileDef("AREA", None, f.createIfcAxis2Placement2D(P(L / 2, W / 2)), L, W)
    base = f.createIfcExtrudedAreaSolid(profile, f.createIfcAxis2Placement3D(P(0, 0, 0)), D(0, 0, 1), T)
    hole = f.createIfcExtrudedAreaSolid(
        f.createIfcCircleProfileDef("AREA", None, f.createIfcAxis2Placement2D(P(CUT + R + offset, W / 2)), R),
        f.createIfcAxis2Placement3D(P(0, 0, -1)),
        D(0, 0, 1),
        T + 2,
    )
    # material of the half space (x < CUT) is removed
    end_cut = f.createIfcHalfSpaceSolid(
        f.createIfcPlane(f.createIfcAxis2Placement3D(P(CUT, 100, 0), D(1, 0, 0), D(0, 0, 1))), True
    )
    shape = f.createIfcBooleanResult("DIFFERENCE", f.createIfcBooleanResult("DIFFERENCE", base, hole), end_cut)
    rep = f.createIfcShapeRepresentation(body, "Body", "CSG", [shape])
    api.run("geometry.assign_representation", f, product=product, representation=rep)
    expected = (L - CUT) * W * T - math.pi * R * R * T - (BEVEL * W / 2 * T if bevel else 0)

    logger = ifcopenshell.logger()
    logger.output_format(logger.FMT_INMEMORY)
    settings = ifcopenshell.geom.settings()
    settings.set("iterator-output", ifcopenshell.ifcopenshell_wrapper.NATIVE)
    shp = ifcopenshell.geom.create_shape(settings, product, logger=logger)
    solid = shp.geometry.item(0)
    assert solid.is_manifold()
    vol = solid.volume().to_double()

    codes = [m.code for m in logger]
    # Notices describe the boolean path; unit/style warnings are unrelated.
    assert "GEO151" not in codes  # No non-manifold result and tolerance retry.
    assert "GEO414" not in codes  # No overlapping-input-edges exemption.
    assert "GEO405" not in codes  # The hole must not be discarded as a narrow operand.
    assert "GEO152" not in codes  # No fallback to the uncut plate.
    assert codes.count("GEO135") == (1 if bevel else 2)  # No tolerance retries.
    if not bevel:
        assert "GEO138" in codes  # The rectangular plate takes the 2D through-hole path.
    else:
        assert "GEO138" not in codes
    assert vol == pytest.approx(expected * 1e-9)
