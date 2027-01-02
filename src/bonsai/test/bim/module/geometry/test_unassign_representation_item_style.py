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

"""Focused regression test for UnassignRepresentationItemStyle with IfcMappedItem."""

import ast
from pathlib import Path
from types import SimpleNamespace

import ifcopenshell

OPERATOR_PATH = Path(__file__).parents[4] / "bonsai" / "bim" / "module" / "geometry" / "operator.py"


def _load_operator_class(tool_stub):
    import ifcopenshell.util.representation

    source = OPERATOR_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(OPERATOR_PATH))
    class_node = next(
        node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "UnassignRepresentationItemStyle"
    )
    module = ast.Module(body=[class_node], type_ignores=[])
    bpy_stub = SimpleNamespace(types=SimpleNamespace(Operator=type("BlenderOperator", (), {})))
    namespace = {
        "bpy": bpy_stub,
        "tool": tool_stub,
        "ifcopenshell": ifcopenshell,
        "poll_editing_representation_item_style": lambda cls, context: True,
    }
    exec(compile(module, str(OPERATOR_PATH), "exec"), namespace)
    return namespace["UnassignRepresentationItemStyle"]


def _build_styled_rect_rep(ifc, style):
    point = ifc.createIfcCartesianPoint((0.0, 0.0, 0.0))
    item = ifc.createIfcRectangleProfileDef("AREA", None, None, 1.0, 2.0)
    solid = ifc.createIfcExtrudedAreaSolid(
        item,
        ifc.createIfcAxis2Placement3D(point),
        ifc.createIfcDirection((0.0, 0.0, 1.0)),
        1.0,
    )
    ifc.createIfcStyledItem(solid, [style])
    rep = ifc.createIfcShapeRepresentation(None, "Body", "SweptSolid", [solid])
    return rep, solid


def test_unassign_representation_item_style_resolves_mapped_item():
    ifc = ifcopenshell.file(schema="IFC4")
    style = ifc.createIfcSurfaceStyle("SharedStyle", "BOTH")

    # Active element with a direct styled representation item.
    active_rep, active_item = _build_styled_rect_rep(ifc, style)
    active_el = ifc.createIfcMember(
        Name="ActiveMember",
        Representation=ifc.createIfcProductDefinitionShape(Representations=[active_rep]),
    )

    # Second selected element whose representation wraps the styled item in an IfcMappedItem.
    mapped_target_rep, mapped_item_geometry = _build_styled_rect_rep(ifc, style)
    origin = ifc.createIfcCartesianPoint((0.0, 0.0, 0.0))
    placement = ifc.createIfcAxis2Placement3D(origin)
    rep_map = ifc.createIfcRepresentationMap(placement, mapped_target_rep)
    mapped_item = ifc.createIfcMappedItem(
        rep_map,
        ifc.createIfcCartesianTransformationOperator3D(LocalOrigin=origin),
    )
    wrapper_rep = ifc.createIfcShapeRepresentation(None, "Body", "MappedRepresentation", [mapped_item])
    mapped_el = ifc.createIfcMember(
        Name="MappedMember",
        Representation=ifc.createIfcProductDefinitionShape(Representations=[wrapper_rep]),
    )

    active_obj = object()
    mapped_obj = object()
    entity_map = {active_obj: active_el, mapped_obj: mapped_el}
    active_props = SimpleNamespace(
        is_editing_item_style=True,
        active_item=SimpleNamespace(ifc_definition_id=active_item.id()),
    )

    unassigned = []
    reloaded = []

    def assign_style_to_representation_item(item, new_style):
        unassigned.append((item, new_style))
        for styled_by in list(getattr(item, "StyledByItem", ())):
            ifc.remove(styled_by)

    tool_stub = SimpleNamespace(
        Ifc=SimpleNamespace(
            Operator=object,
            get_entity=lambda obj: entity_map.get(obj),
            get_entity_by_id=lambda entity_id: ifc.by_id(entity_id),
        ),
        Geometry=SimpleNamespace(
            get_active_or_representation_obj=lambda: active_obj,
            get_object_geometry_props=lambda obj: active_props,
            reload_representation=lambda obj: reloaded.append(obj),
        ),
        Style=SimpleNamespace(
            assign_style_to_representation_item=assign_style_to_representation_item,
        ),
    )

    operator_cls = _load_operator_class(tool_stub)
    op = operator_cls()
    context = SimpleNamespace(selected_objects=[active_obj, mapped_obj])
    op._execute(context)

    assert (active_item, None) in unassigned
    assert (mapped_item_geometry, None) in unassigned
    assert mapped_item not in [item for item, _ in unassigned]
    assert not mapped_item_geometry.StyledByItem
    assert active_obj in reloaded
    assert mapped_obj in reloaded


if __name__ == "__main__":
    test_unassign_representation_item_style_resolves_mapped_item()
    print("PASSED: test_unassign_representation_item_style_resolves_mapped_item")
