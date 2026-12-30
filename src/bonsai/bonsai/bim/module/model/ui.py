# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2020, 2021, 2022 Dion Moult <dion@thinkmoult.com>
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

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import bpy
import ifcopenshell.util.unit
from bpy.types import Panel

import bonsai.bim
import bonsai.tool as tool
from bonsai.bim.helper import prop_with_search
from bonsai.bim.module.model.data import (
    ArrayData,
    AuthoringData,
    DoorData,
    FramingData,
    RailingData,
    RoofData,
    StairData,
    SverchokData,
    WindowData,
)

if TYPE_CHECKING or bpy.app.version >= (5, 0, 0):
    import _bl_ui_utils.layout as bl_ui_utils_layout
else:
    import bl_ui_utils.layout as bl_ui_utils_layout

if TYPE_CHECKING:
    import bonsai.bim.module.model.prop as module_prop


class BIM_MT_type_manager_menu(bpy.types.Menu):
    bl_label = "Type Manager Menu"
    bl_idname = "BIM_MT_type_manager_menu"

    def draw(self, context):
        layout = self.layout
        layout.operator("bim.purge_unused_objects", text="Purge Unused Types", icon="TRASH").object_type = "TYPE"


class BIM_MT_type_menu(bpy.types.Menu):
    bl_label = "Type Menu"
    bl_idname = "BIM_MT_type_menu"
    relating_type_id: bpy.props.IntProperty(name="Relating Type Id")

    def draw(self, context):
        props = tool.Model.get_model_props()
        layout = self.layout
        with bl_ui_utils_layout.operator_context(layout, "INVOKE_REGION_WIN"):
            op = layout.operator("bim.rename_type", icon="GREASEPENCIL", text="Rename Type")
            op.element = props.menu_relating_type_id
        op = layout.operator("bim.select_type", icon="OBJECT_DATA")
        op.relating_type = props.menu_relating_type_id
        op = layout.operator("bim.duplicate_type", icon="DUPLICATE")
        op.element = props.menu_relating_type_id
        layout.separator()
        op = layout.operator("bim.remove_type", icon="X")
        op.element = props.menu_relating_type_id


class LaunchTypeMenu(bpy.types.Operator):
    bl_idname = "bim.launch_type_menu"
    bl_label = "Launch Type Menu"
    relating_type_id: bpy.props.IntProperty(name="Relating Type Id")

    def execute(self, context):
        props = tool.Model.get_model_props()
        props.menu_relating_type_id = self.relating_type_id
        bpy.ops.wm.call_menu(name="BIM_MT_type_menu")
        return {"FINISHED"}


class LaunchTypeManager(bpy.types.Operator):
    bl_idname = "bim.launch_type_manager"
    bl_label = "Launch Type Manager"
    bl_options = {"REGISTER", "UNDO"}
    bl_description = "Browse, Edit and Manage Types"

    def execute(self, context):
        return {"FINISHED"}

    def invoke(self, context, event):
        props = tool.Model.get_model_props()
        props.type_page = 1
        bpy.ops.bim.load_type_thumbnails()
        return context.window_manager.invoke_props_dialog(self, width=550, title="Type Manager", confirm_text="Close")

    def draw(self, context):
        assert self.layout
        props = tool.Model.get_model_props()
        row = self.layout.row(align=True)
        text = f"{AuthoringData.data['total_types']} {AuthoringData.data['ifc_element_type'] or 'Types'}"
        if AuthoringData.data["ifc_element_type"] and AuthoringData.data["total_types"] > 1:
            text += "s"
        row.label(text=text, icon="FILE_VOLUME")
        row.menu("BIM_MT_type_manager_menu", text="", icon="PREFERENCES")

        row = self.layout.row(align=True)
        op = row.operator(
            "bim.add_element", text=f"Create New {AuthoringData.data['ifc_element_type'] or 'Type'}", icon="ADD"
        )
        op.is_specific_tool = bool(AuthoringData.data["ifc_element_type"])
        op.ifc_product = "IfcElementType"
        op.ifc_class = AuthoringData.data["ifc_element_type"] or props.ifc_class or ""

        row = self.layout.row(align=True)
        row.prop(props, "search_name", icon="FILTER", text="")

        columns = self.layout.column_flow(columns=3)
        if AuthoringData.data["total_pages"] > 0:
            row = columns.row(align=True)
            row.alignment = "RIGHT"
            row2 = row.row(align=True)
            row2.label(text="Page")
            row2.prop(props, "type_page", text="", emboss=False)
            row2.label(text=f"/{AuthoringData.data['total_pages']} ")

            prev_page_op = row.row(align=True)
            op = prev_page_op.operator("bim.change_type_page", icon="TRIA_LEFT", text="")
            op.page = AuthoringData.data["prev_page"] or 0
            prev_page_op.enabled = op.page > 0

            next_page_op = row.row(align=True)
            op = next_page_op.operator("bim.change_type_page", icon="TRIA_RIGHT", text="")
            op.page = AuthoringData.data["next_page"] or 0
            next_page_op.enabled = op.page > 0

        flow = self.layout.grid_flow(row_major=True, columns=3, even_columns=True, even_rows=True, align=True)

        relating_type: dict[str, Any]
        for relating_type in AuthoringData.data["paginated_relating_types"]:
            outer_col = flow.column()
            box = outer_col.box()

            row = box.row()
            op = row.operator("bim.set_active_type", text=relating_type["name"], icon="BLANK1", emboss=False)
            op.relating_type = relating_type["id"]

            op = row.operator("bim.launch_type_menu", icon="PREFERENCES", text="", emboss=True)
            op.relating_type_id = relating_type["id"]

            row = box.row()
            row.alignment = "CENTER"
            op = row.operator("bim.set_active_type", text=relating_type["description"], emboss=False)
            op.relating_type = relating_type["id"]

            if icon_id := AuthoringData.type_thumbnails.get(relating_type["id"], 0):
                # Yep, that's EXACTLY how it's done. And I'm proud of it.
                row1 = box.row()
                row1.ui_units_y = 0.01
                row1.template_icon(icon_value=icon_id, scale=4)
                row2 = box.column(align=True)
                row2.operator("bim.set_active_type", text="", emboss=False).relating_type = relating_type["id"]
                row2.operator("bim.set_active_type", text="", emboss=False).relating_type = relating_type["id"]
                row2.operator("bim.set_active_type", text="", emboss=False).relating_type = relating_type["id"]
                is_current_relating_type = relating_type["id"] == AuthoringData.data["relating_type_data"].get("id")
                if is_current_relating_type:
                    active_row = row2.row()
                    active_row.alignment = "CENTER"
                    active_row.label(text="Active", icon="CHECKMARK")
                else:
                    row2.operator("bim.set_active_type", text="", emboss=False).relating_type = relating_type["id"]
            else:
                row = box.row()
                box.operator("bim.load_type_thumbnails", text="", icon="FILE_REFRESH")

            row = box.row()
            row.alignment = "CENTER"
            op = row.operator("bim.set_active_type", text=relating_type["predefined_type"], emboss=False)
            op.relating_type = relating_type["id"]


class BIM_PT_authoring(Panel):
    bl_label = "Architectural"
    bl_idname = "BIM_PT_authoring"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Bonsai"

    def draw(self, context):
        row = self.layout.row(align=True)
        row.operator("bim.generate_space")
        row = self.layout.row(align=True)
        row.operator("bim.generate_spaces_from_walls")
        row = self.layout.row(align=True)
        row.operator("bim.toggle_space_visibility")


class BIM_PT_array(bpy.types.Panel):
    bl_label = "Array"
    bl_idname = "BIM_PT_array"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return tool.Ifc.get() and tool.Ifc.get_entity(context.active_object)

    def draw(self, context):
        if not ArrayData.is_loaded:
            ArrayData.load()

        obj = context.active_object
        assert obj
        props = tool.Model.get_array_props(obj)

        if ArrayData.data["parameters"]:
            row = self.layout.row(align=True)
            row.label(text=ArrayData.data["parameters"]["parent_name"], icon="CON_CHILDOF")
            row.operator("bim.regenerate_array", icon="FILE_REFRESH", text="")
            row.operator("bim.select_array_parent", icon="OBJECT_DATA", text="")
            row.operator("bim.select_all_array_objects", icon="RESTRICT_SELECT_OFF", text="")

            if ArrayData.data["parameters"]["data_dict"]:
                row.operator("bim.add_array", icon="ADD", text="")

            for i, array in enumerate(ArrayData.data["parameters"]["data_dict"]):
                box = self.layout.box()
                if props.editing_item_index == i:
                    row = box.row(align=True)
                    row.prop(props, "count", icon="MOD_ARRAY")
                    row.operator("bim.finish_editing_array", icon="CHECKMARK", text="")
                    row.operator("bim.cancel_editing_array", icon="CANCEL", text="")
                    row = box.row(align=True)
                    row.prop(props, "method")
                    row = box.row(align=True)
                    row.prop(props, "use_local_space")
                    col = box.column()
                    row = col.row(align=True)
                    row.prop(props, "x")
                    row.operator("bim.input_cursor_x_array", icon="CURSOR", text="")
                    row = col.row(align=True)
                    row.prop(props, "y")
                    row.operator("bim.input_cursor_y_array", icon="CURSOR", text="")
                    row = col.row(align=True)
                    row.prop(props, "z")
                    row.operator("bim.input_cursor_z_array", icon="CURSOR", text="")
                    row = col.row(align=True)
                    row.prop(props, "relating_array_object", icon="COPYDOWN")
                else:
                    row = box.row(align=True)
                    name = f"{array['count']} Items ({array.get('method', 'OFFSET').capitalize()})"
                    row.label(text=name, icon="MOD_ARRAY")
                    row.operator("bim.enable_editing_array", icon="GREASEPENCIL", text="").item = i
                    apply_button = row.row(align=True)
                    apply_button.operator("bim.apply_array", text="", icon="CHECKMARK")
                    apply_button.enabled = i == len(ArrayData.data["parameters"]["data_dict"]) - 1
                    row.operator("bim.remove_array", icon="X", text="").item = i
                    row = box.row(align=True)
                    icon = "EMPTY_ARROWS" if array.get("use_local_space", False) else "EMPTY_AXIS"
                    row.label(text=f"X: {array['x']}", icon=icon)
                    row.label(text=f"Y: {array['y']}")
                    row.label(text=f"Z: {array['z']}")
        else:
            row = self.layout.row()
            row.label(text="No Array Found")
            row.operator("bim.add_array", icon="ADD", text="")


class BIM_PT_stair(bpy.types.Panel):
    bl_label = "Stair"
    bl_idname = "BIM_PT_stair"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return tool.Blender.Modifier.is_eligible_for_stair_modifier(context.active_object)

    def draw(self, context):
        if not StairData.is_loaded:
            StairData.load()

        obj = context.active_object
        assert obj
        props = tool.Model.get_stair_props(obj)

        if StairData.data["pset_data"]:
            row = self.layout.row(align=True)
            row.label(text="Stair parameters", icon="IPO_CONSTANT")

            si_conversion = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())

            if props.is_editing:
                calculated_params = tool.Model.get_active_stair_calculated_params()
                row = self.layout.row(align=True)
                row.operator("bim.finish_editing_stair", icon="CHECKMARK", text="Finish Editing")
                row.operator("bim.cancel_editing_stair", icon="CANCEL", text="")
                row = self.layout.row(align=True)

                draw_stair_properties(self.layout, props)
            else:
                calculated_params = StairData.data["calculated_params"]
                row.operator("bim.enable_editing_stair", icon="GREASEPENCIL", text="")
                row.operator("bim.remove_stair", icon="X", text="")
                row = self.layout.row(align=True)
                for prop_name, prop_value in StairData.data["general_params"].items():
                    row = self.layout.row(align=True)
                    if isinstance(prop_value, Iterable) and not isinstance(prop_value, str):
                        row.label(text=f"{prop_name}:")
                        row = self.layout.row(align=True)
                        for prop_value_item in prop_value:
                            if isinstance(prop_value_item, float):
                                row.label(text=tool.Unit.format_distance(prop_value_item * si_conversion))
                            else:
                                row.label(text=str(prop_value_item))
                    else:
                        row.label(text=prop_name)
                        if isinstance(prop_value, float):
                            row.label(text=tool.Unit.format_distance(prop_value * si_conversion))
                        else:
                            row.label(text=str(prop_value))

            # calculated properties
            for prop_name, prop_value in calculated_params.items():
                row = self.layout.row(align=True)
                row.label(text=prop_name)
                if isinstance(prop_value, float):
                    row.label(text=tool.Unit.format_distance(prop_value * si_conversion))
                else:
                    row.label(text=str(prop_value))
        else:
            row = self.layout.row()
            row.label(text="No Stair Found")
            row.operator("bim.add_stair", icon="ADD", text="")


class BIM_PT_wall(bpy.types.Panel):
    bl_label = "Wall"
    bl_idname = "BIM_PT_wall"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if not obj:
            return False
        element = tool.Ifc.get_entity(obj)
        return bool(element) and tool.Parametric.is_wall(element)

    def draw(self, context):
        obj = context.active_object
        if obj is None:
            return
        props = tool.Model.get_wall_props(obj)
        row = self.layout.row(align=True)
        if props.is_editing:
            row.operator("bim.finish_editing_wall", icon="CHECKMARK", text="Finish Editing")
            row.operator("bim.cancel_editing_wall", icon="CANCEL", text="")
        else:
            row.operator("bim.enable_editing_wall", icon="GREASEPENCIL", text="Edit Wall")


class BIM_PT_sverchok(bpy.types.Panel):
    bl_label = "Sverchok"
    bl_idname = "BIM_PT_sverchok"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        # always display modifier if it's IFC object
        return tool.Ifc.get() and tool.Ifc.get_entity(context.active_object)

    def draw(self, context):
        if not SverchokData.is_loaded:
            SverchokData.load()

        if not SverchokData.data["has_sverchok"]:
            self.layout.label(text="Requires Sverchok Add-on", icon="ERROR")
            return

        props = tool.Model.get_sverchok_props(context.active_object)
        self.layout.prop_search(props, "node_group", bpy.data, "node_groups")
        self.layout.operator("bim.create_new_sverchok_graph", icon="ADD")

        self.layout.operator("bim.update_data_from_sverchok", icon="FILE_REFRESH")

        row = self.layout.row()
        row.operator("bim.delete_sverchok_graph", icon="X")
        row.enabled = bool(props.node_group)

        self.layout.operator("bim.import_sverchok_graph", text="Import JSON", icon="RNA")

        row = self.layout.row()
        row.operator("bim.export_sverchok_graph", text="Export to JSON", icon="FILE_BACKUP")
        row.enabled = bool(props.node_group)


class BIM_PT_window(bpy.types.Panel):
    bl_label = "Window"
    bl_idname = "BIM_PT_window"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return tool.Blender.Modifier.is_eligible_for_window_modifier(context.active_object)

    def draw(self, context):
        if not WindowData.is_loaded:
            WindowData.load()

        obj = context.active_object
        assert obj
        props = tool.Model.get_window_props(obj)

        if WindowData.data["pset_data"]:
            row = self.layout.row(align=True)
            row.label(text="Window parameters", icon="OUTLINER_OB_LATTICE")

            if props.is_editing:
                row = self.layout.row(align=True)
                row.operator("bim.finish_editing_window", icon="CHECKMARK", text="Finish Editing")
                row.operator("bim.cancel_editing_window", icon="CANCEL", text="")

                draw_window_properties(self.layout, props)

                self.layout.use_property_split = True
                self.layout.label(text="Material Properties")
                row = prop_with_search(self.layout, props, "lining_material")
                tool.Model.draw_material_ui_select(row, props.lining_material)
                row = prop_with_search(self.layout, props, "framing_material", text="Panel Material")
                tool.Model.draw_material_ui_select(row, props.framing_material)
                row = prop_with_search(self.layout, props, "glazing_material")
                tool.Model.draw_material_ui_select(row, props.glazing_material)
            else:
                row.operator("bim.enable_editing_window", icon="GREASEPENCIL", text="")
                row.operator("bim.remove_window", icon="X", text="")

                box = self.layout.box()
                general_params = WindowData.data["general_params"]
                window_type_prop = props.bl_rna.properties["window_type"].name
                number_of_panels, panels_data = props.window_types_panels[general_params[window_type_prop]]
                for prop_name, prop_value in general_params.items():
                    row = box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))

                self.layout.label(text="Lining properties")
                box = self.layout.box()
                for prop_name, prop_value in WindowData.data["lining_params"].items():
                    row = box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))

                panel_props = WindowData.data["panel_params"]
                self.layout.label(text="Panel properties")

                panel_box = self.layout.box()
                row = panel_box.row()
                cols = [row.column(align=True) for i in range(number_of_panels + 1)]
                cols[0].label(text="")

                for panel_i in range(number_of_panels):
                    r = cols[panel_i + 1].row()
                    r.alignment = "CENTER"
                    r.label(text=f"#{panel_i}")
                    r = cols[panel_i + 1].row()

                for prop_name in panel_props:
                    cols[0].row().label(text=prop_name)
                    for panel_i in range(number_of_panels):
                        r = cols[panel_i + 1].row()
                        r.alignment = "CENTER"
                        prop_value = panel_props[prop_name][panel_i]
                        r.label(text=str(prop_value))
                        r = cols[panel_i + 1].row()
        else:
            row = self.layout.row()
            row.label(text="No Window Found")
            row.operator("bim.add_window", icon="ADD", text="")


class BIM_PT_door(bpy.types.Panel):
    bl_label = "Door"
    bl_idname = "BIM_PT_door"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return tool.Blender.Modifier.is_eligible_for_door_modifier(context.active_object)

    def draw(self, context):
        if not DoorData.is_loaded:
            DoorData.load()

        obj = context.active_object
        assert obj
        props = tool.Model.get_door_props(obj)

        if DoorData.data["pset_data"]:
            row = self.layout.row(align=True)
            row.label(text="Door parameters", icon="OUTLINER_OB_LATTICE")

            if props.is_editing:
                row = self.layout.row(align=True)
                row.operator("bim.finish_editing_door", icon="CHECKMARK", text="Finish Editing")
                row.operator("bim.cancel_editing_door", icon="CANCEL", text="")

                draw_door_properties(self.layout, props)

                self.layout.use_property_split = True
                self.layout.label(text="Material Properties")

                row = prop_with_search(self.layout, props, "lining_material")
                tool.Model.draw_material_ui_select(row, props.lining_material)
                row = prop_with_search(self.layout, props, "framing_material", text="Panel Framing Material")
                tool.Model.draw_material_ui_select(row, props.framing_material)
                if props.transom_thickness:
                    row = prop_with_search(self.layout, props, "glazing_material")
                    tool.Model.draw_material_ui_select(row, props.framing_material)
            else:
                row.operator("bim.enable_editing_door", icon="GREASEPENCIL", text="")
                row.operator("bim.remove_door", icon="X", text="")

                box = self.layout.box()
                for prop_name, prop_value in DoorData.data["general_params"].items():
                    row = box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))

                self.layout.label(text="Lining properties")
                lining_box = self.layout.box()
                for prop_name, prop_value in DoorData.data["lining_params"].items():
                    row = lining_box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))

                self.layout.label(text="Panel properties")
                panel_box = self.layout.box()
                for prop_name, prop_value in DoorData.data["panel_params"].items():
                    row = panel_box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))
        else:
            row = self.layout.row()
            row.label(text="No Door Found")
            row.operator("bim.add_door", icon="ADD", text="")


class BIM_PT_railing(bpy.types.Panel):
    bl_label = "Railing"
    bl_idname = "BIM_PT_railing"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return tool.Blender.Modifier.is_eligible_for_railing_modifier(context.active_object)

    def draw(self, context):
        if not RailingData.is_loaded:
            RailingData.load()

        obj = context.active_object
        assert obj
        props = tool.Model.get_railing_props(obj)

        if RailingData.data["pset_data"]:
            row = self.layout.row(align=True)
            row.label(text="Railing parameters", icon="OUTLINER_OB_LATTICE")

            if props.is_editing:
                row = self.layout.row(align=True)
                row.operator("bim.finish_editing_railing", icon="CHECKMARK", text="Finish Editing")
                row.operator("bim.cancel_editing_railing", icon="CANCEL", text="")

                draw_railing_properties(self.layout, props)
            elif props.is_editing_path:
                row.operator("bim.finish_editing_railing_path", icon="CHECKMARK", text="")
                row.operator("bim.cancel_editing_railing_path", icon="CANCEL", text="")

            else:
                row.operator("bim.enable_editing_railing", icon="GREASEPENCIL", text="")
                row.operator("bim.copy_railing_parameters", icon="COPYDOWN", text="")
                row.operator("bim.enable_editing_railing_path", icon="ANIM", text="")
                # TODO: good for preview but probably should move to .is_editing == True
                # since it's writing to ifc
                row.operator("bim.flip_railing_path_order", icon="ARROW_LEFTRIGHT", text="")
                row.operator("bim.remove_railing", icon="X", text="")

                box = self.layout.box()
                for prop_name, prop_value in RailingData.data["general_params"].items():
                    row = box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))
        else:
            row = self.layout.row()
            row.label(text="No Railing Found")
            row.operator("bim.add_railing", icon="ADD", text="")


class BIM_UL_framing_entries(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname) -> None:
        if item:
            icons = {"V": "SORT_DESC", "H": "FORWARD", "INFILL": "MESH_PLANE"}
            row = layout.row(align=True)
            row.label(text="", icon=icons.get(item.kind, "DOT"))
            row.prop(item, "name", text="", emboss=False)


def _draw_framing_bound(layout: bpy.types.UILayout, props, entry, prefix: str, label: str) -> None:
    row = layout.row(align=True)
    row.prop(entry, f"{prefix}_type", text=label)
    bound_type = getattr(entry, f"{prefix}_type")
    if bound_type == "HEIGHT":
        row.prop(entry, prefix, text="")
    elif bound_type == "MEMBER":
        row.prop_search(entry, f"{prefix}_member", props, "entries", text="")
    if prefix != "level" and bound_type != "HEIGHT":
        row.prop(entry, f"{prefix}_offset", text="Offset")


def _draw_framing_breaks(layout: bpy.types.UILayout, props, entry) -> None:
    row = layout.row(align=True)
    row.label(text="Breaks At")
    row.operator("bim.add_framing_break", text="", icon="ADD")
    for i, item in enumerate(entry.breaks_at):
        row = layout.row(align=True)
        row.prop_search(item, "name", props, "entries", text="")
        row.operator("bim.remove_framing_break", text="", icon="REMOVE").index = i


def _draw_framing_spacing_align(layout: bpy.types.UILayout, entry) -> None:
    if entry.spacing_mode == "FIXED":
        layout.prop(entry, "spacing_align")
        layout.prop(entry, "spacing_offset")
    elif entry.spacing_mode == "MAX":
        layout.prop(entry, "max_align")
        if entry.max_align != "EVEN":
            layout.prop(entry, "spacing_offset")
        else:
            _draw_framing_equal_openings(layout, entry)
    elif entry.spacing_mode == "COUNT":
        _draw_framing_equal_openings(layout, entry)


def _draw_framing_equal_openings(layout: bpy.types.UILayout, entry) -> None:
    layout.prop(entry, "equal_openings")
    if not entry.equal_openings:
        return
    # Without something to measure from, the openings run from the path ends or the
    # base and top, which include the members standing there.
    if entry.kind == "V" and not entry.within.strip() and not entry.at_ends:
        col = layout.column(align=True)
        col.label(text="Openings are measured from the path ends.", icon="INFO")
        col.label(text="Set Within to the entry with the end posts.", icon="BLANK1")
    elif entry.kind == "H" and "MEMBER" not in (entry.bottom_type, entry.top_type):
        col = layout.column(align=True)
        col.label(text="Openings are measured from the base and top.", icon="INFO")
        col.label(text="Set the bounds to the members there.", icon="BLANK1")


def _draw_framing_void_role(layout: bpy.types.UILayout, props, entry) -> bool:
    """Whether the entry frames openings, and if so its settings. True if it does."""
    if entry.kind == "INFILL":
        return False
    row = layout.row(align=True)
    row.label(text="Openings")
    for role in ("NONE", "JAMB") if entry.kind == "V" else ("NONE", "HEAD", "SILL"):
        row.prop_enum(entry, "void_role", role)
    if entry.void_role not in (("JAMB",) if entry.kind == "V" else ("HEAD", "SILL")):
        return False
    row = layout.row(align=True)
    row.label(text="For")
    row.prop(entry, "void_for", expand=True)
    layout.prop(entry, "void_layer")
    if entry.kind == "V":
        layout.prop(entry, "jamb_height", expand=True)
        _draw_framing_bound(layout, props, entry, "top", "Top")
        _draw_framing_bound(layout, props, entry, "bottom", "Bottom")
        _draw_framing_breaks(layout, props, entry)
    col = layout.column(align=True)
    if entry.kind == "V":
        col.label(text="Layer 1 sits against the opening. Sloped", icon="INFO")
        col.label(text="openings use layer 1, and the joint at corners.", icon="BLANK1")
    else:
        col.label(text="Placed by each opening, so it has no level. Layers", icon="INFO")
        col.label(text="stack away from it; a shared layer sits side by side.", icon="BLANK1")
    return True


def draw_framing_entry(layout: bpy.types.UILayout, props, entry) -> None:
    box = layout.box()
    box.prop(entry, "kind")
    if entry.kind in ("V", "H"):
        prop_with_search(box, entry, "profile")
        box.prop(entry, "rotation")
    prop_with_search(box, entry, "material")
    box.prop(entry, "offset")
    if _draw_framing_void_role(box, props, entry):
        return
    row = box.row(align=True)
    row.label(text="Cut by Openings")
    row.prop(entry, "cut_by_edge_voids", text="Edge", toggle=True)
    row.prop(entry, "cut_by_hole_voids", text="Hole", toggle=True)

    if entry.kind == "V":
        row = box.row(align=True)
        row.label(text="At Members Of")
        row.operator("bim.add_framing_at_members_of", text="", icon="ADD")
        for i, item in enumerate(entry.at_members_of):
            row = box.row(align=True)
            row.prop_search(item, "name", props, "entries", text="")
            row.operator("bim.remove_framing_at_members_of", text="", icon="REMOVE").index = i
        if not entry.at_members_of:
            box.prop(entry, "spacing_mode")
            if entry.spacing_mode == "COUNT":
                box.prop(entry, "count")
                _draw_framing_spacing_align(box, entry)
            elif entry.spacing_mode != "NONE":
                box.prop(entry, "spacing")
                _draw_framing_spacing_align(box, entry)
            row = box.row(align=True)
            row.prop(entry, "at_ends", toggle=True)
            row.prop(entry, "at_corners", toggle=True)
            row.prop(entry, "square_cut", toggle=True)
            row.prop(entry, "flush", toggle=True)
            if entry.at_corners:
                box.prop(entry, "butt_corners")
            row = box.row(align=True)
            row.prop_search(entry, "within", props, "entries")
            row.operator("bim.add_framing_within", text="", icon="ADD")
            for i, item in enumerate(entry.within_also):
                row = box.row(align=True)
                row.prop_search(item, "name", props, "entries", text="Also Within")
                row.operator("bim.remove_framing_within", text="", icon="REMOVE").index = i
            if entry.within.strip():
                box.row(align=True).prop(entry, "bay_ends", expand=True)
            box.prop(entry, "bays")
        _draw_framing_bound(box, props, entry, "top", "Top")
        _draw_framing_bound(box, props, entry, "bottom", "Bottom")
        _draw_framing_breaks(box, props, entry)
    elif entry.kind == "H":
        box.prop(entry, "spacing_mode", text="Repeat")
        if entry.spacing_mode == "NONE":
            _draw_framing_bound(box, props, entry, "level", "Level")
            if entry.level_type != "HEIGHT":
                box.prop(entry, "level_offset", text="Offset")
        else:
            if entry.spacing_mode == "COUNT":
                box.prop(entry, "count")
            else:
                box.prop(entry, "spacing")
            _draw_framing_spacing_align(box, entry)
            box.prop_search(entry, "within", props, "entries")
            if entry.within.strip():
                row = box.row(align=True)
                row.prop_enum(entry, "bay_ends", "NONE")
                row.prop_enum(entry, "bay_ends", "REMOVED")
            box.prop(entry, "rows")
            _draw_framing_bound(box, props, entry, "top", "Top")
            _draw_framing_bound(box, props, entry, "bottom", "Bottom")
        box.prop(entry, "flush")
        _draw_framing_breaks(box, props, entry)
        box.prop_search(entry, "between", props, "entries")
        box.prop(entry, "bays")
        row = box.row(align=True)
        row.prop(entry, "extend_start", text="Extend Start")
        row.prop(entry, "extend_end", text="End")
        row = box.row(align=True)
        row.prop(entry, "corner_joint", expand=True)
    else:
        box.prop_search(entry, "between", props, "entries")
        box.prop(entry, "bays")
        _draw_framing_breaks(box, props, entry)
        box.prop_search(entry, "within", props, "entries")
        box.prop(entry, "rows")
        _draw_framing_bound(box, props, entry, "top", "Top")
        _draw_framing_bound(box, props, entry, "bottom", "Bottom")
        box.prop(entry, "thickness")
        box.prop(entry, "gap")
        box.prop(entry, "panel_count")
        if entry.panel_count == 0:
            box.prop(entry, "max_width")
        if entry.panel_count > 0 or entry.max_width > 0:
            box.prop(entry, "joint")


class BIM_PT_framing(bpy.types.Panel):
    bl_label = "Framing"
    bl_idname = "BIM_PT_framing"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        from bonsai.bim.module.model.framing import is_framing_host

        obj = context.active_object
        return bool(obj and is_framing_host(tool.Ifc.get_entity(obj)))

    def draw(self, context):
        if not FramingData.is_loaded:
            FramingData.load()
        obj = context.active_object
        assert obj
        props = tool.Model.get_framing_props(obj)
        layout = self.layout

        if not FramingData.data["pset_data"]:
            if refusal := FramingData.data["refusal"]:
                layout.label(text=refusal, icon="INFO")
                return
            row = layout.row(align=True)
            row.label(text="No Framing Found")
            row.operator("bim.add_framing", text="Add Framing", icon="ADD")
            return

        if owner := FramingData.data["system_owner"]:
            occurrences = FramingData.data["occurrences"]
            layout.label(text=f"System from type: {owner} ({occurrences} occurrences)", icon="FILE_3D")
        if error := FramingData.data["error"]:
            layout.label(text=error, icon="ERROR")

        if props.is_editing:
            row = layout.row(align=True)
            row.operator("bim.finish_editing_framing", icon="CHECKMARK", text="Finish Editing")
            row.operator("bim.cancel_editing_framing", icon="CANCEL", text="")
            from bonsai.bim.module.model.framing import get_preview_error

            if preview_error := get_preview_error(tool.Ifc.get_entity(obj)):
                layout.label(text=preview_error, icon="ERROR")
            layout.prop(props, "height")
            layout.prop(props, "module")
            layout.prop(props, "scope")
            row = layout.row()
            row.template_list("BIM_UL_framing_entries", "", props, "entries", props, "active_entry_index", rows=5)
            col = row.column(align=True)
            col.operator_menu_enum("bim.add_framing_entry", "kind", text="", icon="ADD")
            col.operator("bim.duplicate_framing_entry", text="", icon="DUPLICATE")
            col.operator("bim.remove_framing_entry", text="", icon="REMOVE")
            col.separator()
            col.operator("bim.move_framing_entry", text="", icon="TRIA_UP").direction = "UP"
            col.operator("bim.move_framing_entry", text="", icon="TRIA_DOWN").direction = "DOWN"
            if 0 <= props.active_entry_index < len(props.entries):
                draw_framing_entry(layout, props, props.entries[props.active_entry_index])
            return

        if props.is_editing_path:
            row = layout.row(align=True)
            row.label(text="Editing Path")
            row.operator("bim.finish_editing_framing_path", icon="CHECKMARK", text="")
            row.operator("bim.cancel_editing_framing_path", icon="CANCEL", text="")
            return

        row = layout.row(align=True)
        row.label(text="Framing", icon="MOD_LATTICE")
        row.operator("bim.enable_editing_framing", icon="GREASEPENCIL", text="")
        row.operator("bim.enable_editing_framing_path", icon="ANIM", text="")
        row.operator("bim.create_framing_type", icon="FILE_3D", text="")
        row.operator("bim.remove_framing", icon="X", text="")
        if (height := FramingData.data["height"]) is not None:
            row = layout.row(align=True)
            row.label(text=f"Height: {height}")
            row.operator("bim.edit_framing_height", icon="GREASEPENCIL", text="")
        box = layout.box()
        for line in FramingData.data["summary"]:
            box.label(text=line)


class BIM_PT_roof(bpy.types.Panel):
    bl_label = "Roof"
    bl_idname = "BIM_PT_roof"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return tool.Blender.Modifier.is_eligible_for_roof_modifier(context.active_object)

    def draw(self, context):
        if not RoofData.is_loaded:
            RoofData.load()

        obj = context.active_object
        assert obj
        props = tool.Model.get_roof_props(obj)

        if RoofData.data["pset_data"]:
            row = self.layout.row(align=True)
            row.label(text="Roof parameters", icon="OUTLINER_OB_LATTICE")

            if props.is_editing:
                row = self.layout.row(align=True)
                row.operator("bim.finish_editing_roof", icon="CHECKMARK", text="Finish Editing")
                row.operator("bim.cancel_editing_roof", icon="CANCEL", text="")

                draw_roof_properties(self.layout, props)
            elif props.is_editing_path:
                row.operator("bim.finish_editing_roof_path", icon="CHECKMARK", text="")
                row.operator("bim.cancel_editing_roof_path", icon="CANCEL", text="")
            else:
                row.operator("bim.enable_editing_roof", icon="GREASEPENCIL", text="")
                row.operator("bim.copy_roof_parameters", icon="COPYDOWN", text="")
                row.operator("bim.enable_editing_roof_path", icon="ANIM", text="")
                row.operator("bim.remove_roof", icon="X", text="")

                box = self.layout.box()
                for prop_name, prop_value in RoofData.data["general_params"].items():
                    row = box.row(align=True)
                    row.label(text=prop_name)
                    row.label(text=str(prop_value))
        else:
            row = self.layout.row()
            row.label(text="No Roof Found")
            row.operator("bim.add_roof", icon="ADD", text="")


class BIM_PT_external_parametric_geometry(bpy.types.Panel):
    bl_label = "External Parametric Geometry"
    bl_idname = "BIM_PT_external_parametric_geometry"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_options = {"DEFAULT_CLOSED"}
    bl_parent_id = "BIM_PT_tab_parametric_geometry"

    @classmethod
    def poll(cls, context):
        return (obj := context.active_object) and obj.type == "MESH"

    def draw(self, context):
        obj = context.active_object
        assert obj
        layout = self.layout
        assert layout
        props = tool.Model.get_epg_props(obj)

        row = layout.row(align=True)
        row.alignment = "RIGHT"

        if not props.is_editing:
            row.prop(props, "is_editing", icon="GREASEPENCIL", text="")
            return

        row.operator("bim.apply_external_parametric_geometry", icon="CHECKMARK", text="")
        row.prop(props, "is_editing", icon="CANCEL", text="")
        layout.prop(props, "geometry_source")
        if props.geometry_source == "GEONODES":
            row = layout.row(align=True)
            row.prop_search(props, "geo_nodes", bpy.data, "node_groups")
            if props.geo_nodes:
                assert (modifier := tool.Model.get_epg_modifier(obj))
                inputs = tool.Model.get_parametric_geometry_inputs(modifier)
                # NOTE: users won't be able to see inputs descriptions.
                # If we add group node inputs as modifiers inputs, descriptions will be visible.
                # But then we need to ensure inputs are up to date
                # (e.g. probably just by adding a refresh button).
                for input in inputs:
                    row = layout.row(align=True)
                    row.prop(input, "default_value", text=input.name)
        elif props.geometry_source == "IFCSVERCHOK":
            row = layout.row(align=True)
            row.prop(props, "sverchok_nodes")
            if props.sverchok_nodes:
                # TODO: Updating mesh in `draw` is not ideal,
                # should find a way to update only on graph changes.
                res = tool.Model.update_mesh_from_sverchok(obj, props.sverchok_nodes)
                if res is not None:
                    layout.label(text=f"Error Updating from Graph, See System Console", icon="ERROR")

                layout.label(text="Parameters:")
                box = layout.box()

                group_node = tool.Model.get_ifcsverchok_group_node(props.sverchok_nodes)
                node_tree = group_node.node_tree

                for socket, interface_socket in zip(group_node.inputs, node_tree.sockets("INPUT")):
                    socket.draw_group_property(box, socket.name, interface_socket)


def draw_door_properties(layout: bpy.types.UILayout, props: module_prop.BIMDoorProperties) -> None:
    """Draw door properties UI (shared between properties panel and preferences)."""
    # General properties
    general_props = props.get_general_kwargs()
    for prop in general_props:
        layout.prop(props, prop)

    # Lining properties
    layout.label(text="Lining Properties")
    lining_props = props.get_lining_kwargs()
    for prop in lining_props:
        layout.prop(props, prop)

    # Panel properties
    layout.label(text="Panel Properties")
    panel_props = props.get_panel_kwargs()
    for prop in panel_props:
        layout.prop(props, prop)


def draw_window_properties(layout: bpy.types.UILayout, props: module_prop.BIMWindowProperties) -> None:
    """Draw window properties UI (shared between properties panel and preferences)."""
    number_of_panels, panels_data = props.window_types_panels[props.window_type]

    # General and lining properties
    general_props = props.get_general_kwargs()
    for prop in general_props:
        layout.prop(props, prop)

    layout.label(text="Lining Properties")
    lining_props = props.get_lining_kwargs()
    for prop in lining_props:
        layout.prop(props, prop)

    # Panel properties (special layout for multiple panels)
    panel_props = props.get_panel_kwargs()
    layout.label(text="Panel Properties")

    panel_box = layout.box()
    row = panel_box.row()
    cols = [row.column(align=True) for i in range(number_of_panels + 1)]

    cols[0].label(text="")

    for panel_i in range(number_of_panels):
        r = cols[panel_i + 1].row()
        r.alignment = "CENTER"
        r.label(text=f"#{panel_i}")
        r = cols[panel_i + 1].row()

    for prop in panel_props:
        cols[0].label(text=f"{props.bl_rna.properties[prop].name}")
        for panel_i in range(number_of_panels):
            cols[panel_i + 1].prop(props, prop, index=panel_i, text="")


def draw_railing_properties(layout: bpy.types.UILayout, props: module_prop.BIMRailingProperties) -> None:
    """Draw railing properties UI (shared between properties panel and preferences)."""
    general_props = props.get_general_kwargs()
    for prop in general_props:
        if prop == "support_spacing" and props.use_manual_supports:
            row = layout.row()
            row.prop(props, prop)
            row.active = False
            continue
        layout.prop(props, prop)


def draw_roof_properties(layout: bpy.types.UILayout, props: module_prop.BIMRoofProperties) -> None:
    """Draw roof properties UI (shared between properties panel and preferences)."""
    # General properties
    general_props = props.get_general_kwargs()
    for prop in general_props:
        layout.prop(props, prop)


def draw_stair_properties(layout: bpy.types.UILayout, props: module_prop.BIMStairProperties) -> None:
    """Draw stair properties UI (shared between properties panel and preferences)."""
    for prop_name in props.get_props_kwargs():
        # Skip custom_tread_lock as it's handled with custom_first_last_tread_run
        if prop_name == "custom_tread_lock":
            continue

        prop_value = getattr(props, prop_name)

        # Special handling for custom_first_last_tread_run
        if prop_name == "custom_first_last_tread_run":
            # Draw the lock toggle
            row_lock = layout.row(align=True)
            lock_text = "Lock First/Last Treads" if not props.custom_tread_lock else "Unlock First/Last Treads"
            row_lock.prop(
                props,
                "custom_tread_lock",
                text=lock_text,
                icon="LOCKED" if props.custom_tread_lock else "UNLOCKED",
            )

            # Only show the custom values input if unlocked
            if not props.custom_tread_lock:
                prop_readable_name = props.bl_rna.properties[prop_name].name
                layout.label(text=f"{prop_readable_name}:")
                layout.prop(props, prop_name, text="")
        elif isinstance(prop_value, Iterable) and not isinstance(prop_value, str):
            prop_readable_name = props.bl_rna.properties[prop_name].name
            layout.label(text=f"{prop_readable_name}:")
            layout.prop(props, prop_name, text="")
        else:
            layout.prop(props, prop_name)

        if prop_name == "height":  # Weak but we just want to insert this inside props drawing
            row_length = layout.row(align=True)
            row_length.prop(props, "total_length_target")
            row_length.prop(
                props,
                "total_length_lock",
                text="",
                icon="LOCKED" if props.total_length_lock else "UNLOCKED",
            )


def add_menu(self: bpy.types.Menu, context: bpy.types.Context) -> None:
    self.layout.operator_context = "INVOKE_REGION_WIN"
    self.layout.operator("bim.add_element", icon_value=bonsai.bim.icons["IFC"].icon_id, text="IFC Element")
    self.layout.separator()
