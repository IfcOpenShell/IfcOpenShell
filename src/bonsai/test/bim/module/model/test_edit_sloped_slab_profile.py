# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.
#
# This file was generated with the assistance of an AI coding tool.

"""A sloped slab's profile is edited in plan, so its outline is foreshortened on
the way into edit mode and must be restored exactly on the way out."""

import math

import bpy
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.util.element
import ifcopenshell.util.representation
import ifcopenshell.util.unit
import numpy as np
import pytest

import bonsai.tool as tool
from test.bim.bootstrap import NewFile

pytestmark = pytest.mark.model

SQUARE = [(0.0, 1.0), (3.0, 1.0), (3.0, 3.0), (0.0, 3.0)]
ARC = [(0.0, 1.0), (3.0, 1.0), (3.0, 3.0), (1.5, 3.5), (0.0, 3.0)]


def add_sloped_slab(schema, x_angle, position_y):
    tool.Project.get_project_props().export_schema = schema
    bpy.ops.bim.create_project()
    ifc_file = tool.Ifc.get()
    unit_scale = ifcopenshell.util.unit.calculate_unit_scale(ifc_file)
    slab_type = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcSlabType", predefined_type="FLOOR")
    ifcopenshell.api.material.assign_material(ifc_file, products=[slab_type], type="IfcMaterialLayerSet")
    layer = ifcopenshell.api.material.add_layer(
        ifc_file,
        layer_set=ifcopenshell.util.element.get_material(slab_type),
        material=ifcopenshell.api.material.add_material(ifc_file, name="Concrete"),
    )
    ifcopenshell.api.material.edit_layer(ifc_file, layer=layer, attributes={"LayerThickness": 0.2 / unit_scale})
    pset = ifcopenshell.api.pset.add_pset(ifc_file, product=slab_type, name="EPset_Parametric")
    ifcopenshell.api.pset.edit_pset(ifc_file, pset=pset, properties={"LayerSetDirection": "AXIS3"})
    bpy.ops.object.empty_add()
    tool.Ifc.link(slab_type, bpy.context.active_object)
    props = tool.Model.get_model_props()
    props.ifc_class = "IfcSlabType"
    props.x_angle = x_angle
    bpy.ops.bim.add_occurrence(relating_type_id=slab_type.id())
    obj = bpy.context.active_object
    extrusion = get_extrusion(obj)
    if position_y:
        location = ifc_file.createIfcCartesianPoint((0.0, position_y / unit_scale, 0.0))
        extrusion.Position = ifc_file.createIfcAxis2Placement3D(location)
    return obj, unit_scale


def get_extrusion(obj):
    body = ifcopenshell.util.representation.get_representation(tool.Ifc.get_entity(obj), "Model", "Body", "MODEL_VIEW")
    return tool.Model.get_extrusion(body)


def create_profile(kind, unit_scale):
    ifc_file = tool.Ifc.get()

    def point(x, y):
        return ifc_file.createIfcCartesianPoint((x / unit_scale, y / unit_scale))

    def indexed(coords, segments=None):
        coords = [(x / unit_scale, y / unit_scale) for x, y in coords]
        return ifc_file.createIfcIndexedPolyCurve(ifc_file.createIfcCartesianPointList2D(coords), segments)

    def circle(x, y, radius):
        return ifc_file.createIfcCircle(ifc_file.createIfcAxis2Placement2D(point(x, y)), radius / unit_scale)

    if kind == "rectangle":
        position = ifc_file.createIfcAxis2Placement2D(point(1.5, 2.0))
        return ifc_file.createIfcRectangleProfileDef("AREA", None, position, 3.0 / unit_scale, 2.0 / unit_scale)
    elif kind == "polyline":
        points = [point(*co) for co in SQUARE]
        curve = ifc_file.createIfcPolyline(points + points[:1])
    elif kind == "indexed":
        curve = indexed(SQUARE + SQUARE[:1])
    elif kind == "arc":
        line, arc = ifc_file.createIfcLineIndex, ifc_file.createIfcArcIndex
        curve = indexed(ARC, [line((1, 2)), line((2, 3)), arc((3, 4, 5)), line((5, 1))])
    elif kind == "circle":
        curve = circle(1.0, 2.0, 0.5)
    elif kind == "circular hole":
        return ifc_file.createIfcArbitraryProfileDefWithVoids(
            "AREA", None, indexed(SQUARE + SQUARE[:1]), [circle(1.0, 2.0, 0.5)]
        )
    return ifc_file.createIfcArbitraryClosedProfileDef("AREA", None, curve)


def get_points(curve, unit_scale):
    """Distinct points, or a circle's centre and radius, in SI units and sorted."""
    if curve.is_a("IfcCircle"):
        coords = [(*curve.Position.Location.Coordinates, curve.Radius)]
    elif curve.is_a("IfcPolyline"):
        coords = [p.Coordinates for p in curve.Points]
    else:
        coords = curve.Points.CoordList
    return sorted({tuple(round(c * unit_scale, 4) + 0.0 for c in co) for co in coords})


class TestEditSlopedSlabProfile(NewFile):
    @pytest.mark.parametrize("position_y", (0.0, 0.7))
    @pytest.mark.parametrize("x_angle", (0.0, math.radians(30), math.radians(-30)))
    @pytest.mark.parametrize(
        ("schema", "kind"),
        (
            ("IFC4", "rectangle"),
            ("IFC4", "polyline"),
            ("IFC4", "indexed"),
            ("IFC4", "arc"),
            ("IFC4", "circle"),
            ("IFC4", "circular hole"),
            ("IFC2X3", "rectangle"),
            ("IFC2X3", "polyline"),
        ),
    )
    def test_an_unedited_profile_keeps_its_size(self, schema, kind, x_angle, position_y):
        obj, unit_scale = add_sloped_slab(schema, x_angle, position_y)
        get_extrusion(obj).SweptArea = create_profile(kind, unit_scale)
        for _ in range(2):
            tool.Blender.select_and_activate_single_object(bpy.context, obj)
            bpy.ops.bim.enable_editing_extrusion_profile()
            in_plan = [(round(v.co.x, 4), round(v.co.y, 4)) for v in obj.data.vertices]
            bpy.ops.bim.edit_extrusion_profile()

            profile = get_extrusion(obj).SweptArea
            if kind == "circle":
                expected = [(1.0, 2.0, 0.5)]
            else:
                expected = ARC if kind == "arc" else SQUARE
                # The outline is shown in plan, whatever its curve type.
                expected_plan = [(x, (y + position_y) * math.cos(x_angle)) for x, y in expected]
                assert np.allclose(sorted(in_plan[: len(expected)]), sorted(expected_plan), atol=2e-4)
            assert np.allclose(get_points(profile.OuterCurve, unit_scale), sorted(expected), atol=2e-4)
            if kind == "circular hole":
                assert np.allclose(get_points(profile.InnerCurves[0], unit_scale), [(1.0, 2.0, 0.5)], atol=2e-4)
