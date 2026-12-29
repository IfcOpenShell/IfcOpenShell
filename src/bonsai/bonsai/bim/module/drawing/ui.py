# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2020, 2021 Dion Moult <dion@thinkmoult.com>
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

from typing import TYPE_CHECKING, Optional, Union

import bpy
from bpy.types import Panel

import bonsai.bim.helper
import bonsai.tool as tool
from bonsai.bim.module.drawing.data import (
    ELEMENT_CLASSES,
    DecoratorData,
    DocumentsData,
    DrawingsData,
    ElementClassesData,
    ElementFiltersData,
    ProductAssignmentsData,
    SheetsData,
)

if TYPE_CHECKING:
    from bonsai.bim.module.drawing.prop import DocProperties, Drawing, Sheet


class BIM_PT_camera(Panel):
    bl_label = "Active Drawing"
    bl_idname = "BIM_PT_camera"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_tab_drawings"

    def draw(self, context):
        assert context.scene and self.layout
        camera = context.scene.camera
        if not camera:
            row = self.layout.row()
            row.label(text="No Active Drawing", icon="ERROR")
            return

        if not tool.Ifc.get_entity(camera):
            self.layout.label(text="This is not a BIM camera.")
            return

        assert isinstance(camera_data := camera.data, bpy.types.Camera)
        props = tool.Drawing.get_camera_props(camera)
        self.layout.use_property_split = True
        dprops = tool.Drawing.get_document_props()

        col = self.layout.column(align=True)
        row = col.row(align=True)
        row.prop(props, "has_underlay", icon="OUTLINER_OB_IMAGE")
        row.prop(dprops, "should_use_underlay_cache", text="", icon="FILE_REFRESH")
        row = col.row(align=True)
        row.prop(props, "has_linework", icon="IMAGE_DATA")
        row.prop(dprops, "should_use_linework_cache", text="", icon="FILE_REFRESH")
        row = col.row(align=True)
        row.prop(props, "has_annotation", icon="MOD_EDGESPLIT")
        row.prop(dprops, "should_use_annotation_cache", text="", icon="FILE_REFRESH")

        # Drawing linked projects.
        row = col.row(align=True)
        row.prop(dprops, "should_draw_linked_projects")
        if dprops.should_draw_linked_projects:
            header, panel = self.layout.panel("links_to_draw")
            header.label(text="Linked Projects to Draw", icon="OUTPUT")

            pprops = tool.Project.get_project_props()
            links = list(pprops.get_loaded_links())
            if panel:
                if links:
                    for link in links:
                        row = panel.row(align=True)
                        split = row.split(factor=0.9)
                        split.label(text=link.filepath, icon="FILE")
                        split.prop(link, "include_in_drawings", text="")
                else:
                    panel.label(text="No IFC projects linked and loaded.")

        row = self.layout.row(align=True)
        row.prop(props, "target_view")

        if props.target_view == "MODEL_VIEW":
            row = self.layout.row()
            row.prop(props, "camera_type")
            if props.camera_type == "PERSP":
                row = self.layout.row(align=True)
                row.prop(camera_data, "shift_x", text="Camera Shift X/Y:")
                row.prop(camera_data, "shift_y", text="")

        row = self.layout.row()
        row.prop(props, "linework_mode")
        row = self.layout.row()
        row.prop(props, "generate_material_layers")
        if props.linework_mode == "OPENCASCADE":
            row = self.layout.row()
            row.prop(props, "fill_mode")
            row = self.layout.row()
            row.prop(props, "cut_mode")

        row = self.layout.row()
        row.prop(props, "use_edge_classification")
        if props.use_edge_classification:
            row = self.layout.row()
            row.prop(props, "render_creases")
            row.prop(props, "valley_angle_min_degrees")
            row = self.layout.row()
            row.prop(props, "render_sharp")
            row.prop(props, "ridge_angle_min_degrees")
            row = self.layout.row()
            row.prop(props, "render_flush")

        row = self.layout.row()
        row.prop(props, "width")
        row = self.layout.row()
        row.prop(props, "height")

        render = context.scene.render
        MEGAPIXELS_WARNING_THRESHOLD = 50
        # See #6686.
        if (
            props.has_underlay
            and str(render.engine) == tool.Blender.get_eevee_name()
            and ((megapixels := (render.resolution_x * render.resolution_y / 10**6)) > MEGAPIXELS_WARNING_THRESHOLD)
        ):
            box = self.layout.box()
            box.label(
                text=f"Resulting image size is {render.resolution_x} x {render.resolution_y} ({round(megapixels, 2)} MP).",
                icon="ERROR",
            )
            box.label(
                text=(f"Which is more than {MEGAPIXELS_WARNING_THRESHOLD} megapixels and will require a lot of VRAM.")
            )
            box.label(text="Underlay render might crash if VRAM requirement is not met.")

        row = self.layout.row()
        row.prop(camera_data, "clip_end", text="Depth")

        row = self.layout.row(align=True)
        row.prop(props, "diagram_scale", text="Scale")
        row.prop(props, "is_nts", text="", icon="MOD_EDGESPLIT")

        if props.diagram_scale == "CUSTOM":
            row = self.layout.row(align=True)
            row.prop(props, "custom_scale_numerator", text="Custom Scale")
            row.prop(props, "custom_scale_denominator", text="")

        if props.has_underlay:
            row = self.layout.row()
            row.prop(props, "dpi")


class BIM_PT_element_filters(Panel):
    bl_label = "Element Filters"
    bl_idname = "BIM_PT_element_filters"
    bl_options = {"DEFAULT_CLOSED"}
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_camera"

    @classmethod
    def poll(cls, context):
        return bool((camera := context.scene.camera) and tool.Ifc.get_entity(camera))

    def draw(self, context):
        if not ElementFiltersData.is_loaded:
            ElementFiltersData.load()

        assert context.scene and (camera := context.scene.camera)
        props = tool.Drawing.get_camera_props(camera)

        if props.filter_mode == "INCLUDE":
            bonsai.bim.helper.draw_filter(
                self.layout, props.include_filter_groups, ElementFiltersData, "drawing_include"
            )
            row = self.layout.row(align=True)
            row.operator(
                "bim.edit_element_filter", icon="CHECKMARK", text="Save Include Filter"
            ).filter_mode = "INCLUDE"
            row.operator("bim.enable_editing_element_filter", icon="CANCEL", text="").filter_mode = "NONE"
        elif props.filter_mode == "EXCLUDE":
            bonsai.bim.helper.draw_filter(
                self.layout, props.exclude_filter_groups, ElementFiltersData, "drawing_exclude"
            )
            row = self.layout.row(align=True)
            row.operator(
                "bim.edit_element_filter", icon="CHECKMARK", text="Save Exclude Filter"
            ).filter_mode = "EXCLUDE"
            row.operator("bim.enable_editing_element_filter", icon="CANCEL", text="").filter_mode = "NONE"
        else:
            row = self.layout.row(align=True)
            text = "Include Filter" if ElementFiltersData.data["has_include_filter"] else "No Include Filter Found"
            icon = "GREASEPENCIL" if ElementFiltersData.data["has_include_filter"] else "ADD"
            row.label(text=text, icon="FILTER")
            row.operator("bim.enable_editing_element_filter", icon=icon, text="").filter_mode = "INCLUDE"
            row = self.layout.row(align=True)
            text = "Exclude Filter" if ElementFiltersData.data["has_exclude_filter"] else "No Exclude Filter Found"
            icon = "GREASEPENCIL" if ElementFiltersData.data["has_exclude_filter"] else "ADD"
            row.label(text=text, icon="FILTER")
            row.operator("bim.exclude_annotation", icon="REMOVE", text="")
            row.operator("bim.enable_editing_element_filter", icon=icon, text="").filter_mode = "EXCLUDE"


class BIM_PT_drawing_underlay(Panel):
    bl_label = "Drawing Underlay"
    bl_idname = "BIM_PT_drawing_underlay"
    bl_options = {"DEFAULT_CLOSED"}
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_camera"

    @classmethod
    def poll(cls, context):
        return bool((camera := context.scene.camera) and tool.Ifc.get_entity(camera))

    def draw(self, context):
        assert self.layout
        layout = self.layout
        layout.use_property_split = True
        assert context.scene and (camera := context.scene.camera)
        dprops = tool.Drawing.get_document_props()
        props = tool.Drawing.get_camera_props(camera)
        drawing_style = props.get_active_drawing_style()

        if not DrawingsData.is_loaded:
            DrawingsData.load()
        drawing_pset_data = DrawingsData.data["active_drawing_pset_data"]

        row = layout.row(align=True)
        current_shading_style = drawing_pset_data.get("CurrentShadingStyle", None)
        if current_shading_style is None:
            row.label(text="Current style is not set.")
        else:
            row.label(text="Current Shading Style:")
            row.label(text=current_shading_style)
        row.operator("bim.add_drawing_style", icon="ADD", text="")
        if drawing_style:
            row.operator("bim.remove_drawing_style", icon="X", text="").index = props.active_drawing_style_index
        row.operator("bim.reload_drawing_styles", icon="FILE_REFRESH", text="")

        if not dprops.drawing_styles:
            return
        layout.template_list(
            "BIM_UL_generic",
            "BIM_UL_generic_drawing_styles",
            dprops,
            "drawing_styles",
            props,
            "active_drawing_style_index",
        )

        if drawing_style is None:
            return

        row = layout.row(align=True)
        row.prop(drawing_style, "name")

        row = layout.row()
        row.prop(drawing_style, "render_type")

        row = layout.row(align=True)
        row.operator("bim.save_drawing_style")
        row.operator("bim.activate_drawing_style")


class BIM_PT_drawings(Panel):
    bl_label = "Drawings"
    bl_idname = "BIM_PT_drawings"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_tab_drawings"
    bl_options = {"HIDE_HEADER"}

    def draw(self, context):
        if not DrawingsData.is_loaded:
            DrawingsData.load()

        if not DrawingsData.data["has_saved_ifc"]:
            draw_project_not_saved_ui(self)
            return

        self.props = tool.Drawing.get_document_props()

        if not self.props.is_editing_drawings:
            row = self.layout.row(align=True)
            row.label(text=f"{DrawingsData.data['total_drawings']} Drawings Found", icon="IMAGE_DATA")
            row.operator("bim.load_drawings", text="", icon="IMPORT")
            return

        row = self.layout.row(align=True)
        row.prop(self.props, "target_view", text="")
        row.prop(self.props, "location_hint", text="")
        row.operator("bim.add_drawing", text="", icon="ADD")
        row.operator("bim.disable_editing_drawings", text="", icon="CANCEL")

        if self.props.drawings:
            if self.props.active_drawing_index < len(self.props.drawings):
                active_drawing = self.props.drawings[self.props.active_drawing_index]
                row = self.layout.row(align=True)
                row2 = row.row(align=True)
                row2.operator("bim.remove_drawing", icon="X", text="").drawing = active_drawing.ifc_definition_id

                row2.separator(factor=0.5, type="SPACE")

                row2.operator(
                    "bim.duplicate_drawing", icon="DUPLICATE", text=""
                ).drawing = active_drawing.ifc_definition_id

                row3 = row.row(align=True)
                row3.alignment = "RIGHT"

                row3.operator("bim.activate_model", icon="VIEW3D", text="")

                row3.separator(factor=0.5, type="SPACE")

                row3.operator("bim.copy_annotation_to_drawing", icon="PASTEDOWN", text="")

                row3.operator("bim.select_all_drawings", icon="CHECKBOX_HLT", text="")
                row3.operator("bim.create_drawing", text="", icon="OUTPUT")
                row3.operator("bim.convert_svg_to_dxf", text="", icon="SEQ_PREVIEW").view = active_drawing.name
                row3.operator("bim.open_drawing", icon="HIDE_OFF", text="").view = active_drawing.name
            self.layout.template_list(
                "BIM_UL_drawinglist", "", self.props, "drawings", self.props, "active_drawing_index"
            )
            self.layout.prop(self.props, "show_drawings_on_sheets_only")
            self.layout.prop(self.props, "show_selected_drawings_only")


class BIM_PT_schedules(Panel):
    bl_label = "Schedules"
    bl_idname = "BIM_PT_schedules"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_tab_schedules"
    bl_options = {"HIDE_HEADER"}

    def draw(self, context):
        if not DocumentsData.is_loaded:
            DocumentsData.load()

        if not DocumentsData.data["has_saved_ifc"]:
            draw_project_not_saved_ui(self)
            return

        self.props = tool.Drawing.get_document_props()

        if not self.props.is_editing_schedules:
            row = self.layout.row(align=True)
            row.label(text=f"{DocumentsData.data['total_schedules']} Schedules Found", icon="PRESET")
            row.operator("bim.load_schedules", text="", icon="IMPORT")
            return

        row = self.layout.row(align=True)
        row.operator("bim.add_schedule", icon="ADD")
        row.operator("bim.disable_editing_schedules", text="", icon="CANCEL")

        if self.props.schedules:
            if self.props.active_schedule_index < len(self.props.schedules):
                active_schedule = self.props.schedules[self.props.active_schedule_index]
                row = self.layout.row(align=True)
                row.alignment = "RIGHT"
                row.operator("bim.open_schedule", icon="URL", text="").schedule = active_schedule.ifc_definition_id
                row.operator(
                    "bim.build_schedule", icon="LINENUMBERS_ON", text=""
                ).schedule = active_schedule.ifc_definition_id
                row.operator("bim.remove_schedule", icon="X", text="").schedule = active_schedule.ifc_definition_id

            self.layout.template_list(
                "BIM_UL_generic",
                "BIM_UL_generic_schedules",
                self.props,
                "schedules",
                self.props,
                "active_schedule_index",
            )


def draw_project_not_saved_ui(self):
    row = self.layout.row()
    row.label(text="Project Not Yet Saved", icon="ERROR")


class BIM_PT_references(Panel):
    bl_label = "References"
    bl_idname = "BIM_PT_references"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_tab_references"
    bl_options = {"HIDE_HEADER"}

    def draw(self, context):
        if not DocumentsData.is_loaded:
            DocumentsData.load()

        if not DocumentsData.data["has_saved_ifc"]:
            draw_project_not_saved_ui(self)
            return

        self.props = tool.Drawing.get_document_props()

        if not self.props.is_editing_references:
            row = self.layout.row(align=True)
            row.label(text=f"{DocumentsData.data['total_references']} References Found", icon="IMAGE_REFERENCE")
            row.operator("bim.load_references", text="", icon="IMPORT")
            return

        row = self.layout.row(align=True)
        row.operator("bim.add_reference", icon="ADD")
        row.operator("bim.disable_editing_references", text="", icon="CANCEL")

        if self.props.references:
            if self.props.active_reference_index < len(self.props.references):
                active_reference = self.props.references[self.props.active_reference_index]
                row = self.layout.row(align=True)
                row.alignment = "RIGHT"
                row.operator("bim.open_reference", icon="URL", text="").reference = active_reference.ifc_definition_id
                row.operator("bim.remove_reference", icon="X", text="").reference = active_reference.ifc_definition_id

            self.layout.template_list(
                "BIM_UL_generic",
                "BIM_UL_generic_references",
                self.props,
                "references",
                self.props,
                "active_reference_index",
            )


class BIM_PT_sheets(Panel):
    bl_label = "Sheets"
    bl_idname = "BIM_PT_sheets"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"
    bl_parent_id = "BIM_PT_tab_sheets"
    bl_options = {"HIDE_HEADER"}

    def draw(self, context):
        if not SheetsData.is_loaded:
            SheetsData.load()

        if not SheetsData.data["has_saved_ifc"]:
            draw_project_not_saved_ui(self)
            return

        assert self.layout
        self.props = tool.Drawing.get_document_props()

        if not self.props.is_editing_sheets:
            row = self.layout.row(align=True)
            row.label(text=f"{SheetsData.data['total_sheets']} Sheets Found", icon="FILE")
            row.operator("bim.load_sheets", text="", icon="IMPORT")
            return

        row = self.layout.row(align=True)
        row.prop(self.props, "titleblock", text="")
        row.operator("bim.add_sheet", text="", icon="ADD")
        row.operator("bim.disable_editing_sheets", text="", icon="CANCEL")

        active_sheet = tool.Drawing.get_active_sheet_item()
        if active_sheet:
            row = self.layout.row(align=True)
            row2 = row.row(align=True)
            if active_sheet.is_sheet:
                row2.operator("bim.remove_sheet", icon="X", text="").sheet = active_sheet.ifc_definition_id
            else:
                row2.operator(
                    "bim.remove_drawing_from_sheet", icon="X", text=""
                ).reference = active_sheet.ifc_definition_id

            row2.separator(factor=0.5, type="SPACE")

            row2.operator("bim.duplicate_sheet", icon="DUPLICATE", text="").drawing = active_sheet.ifc_definition_id
            row2.operator("bim.open_documentation_web_ui", icon="URL", text="")

            row3 = row.row(align=True)
            row3.alignment = "RIGHT"

            op = row3.operator("bim.activate_drawing_from_sheet", icon="OUTLINER_OB_CAMERA", text="")

            if active_sheet.reference_type == "DRAWING":
                drawingnamesvg = active_sheet.name
                drawingname = drawingnamesvg.split(".svg")[0]
                ifc_file = tool.Ifc.get()
                ifc_annotations = ifc_file.by_type("IfcAnnotation")
                drawingid = None
                for annotation in ifc_annotations:
                    if annotation.ObjectType != "DRAWING":
                        continue
                    Annotation_Name = annotation.Name.replace(",", "")  # Remove commas
                    if Annotation_Name == drawingname:
                        drawingid = annotation.id()
                        break
                if drawingid is not None:
                    op.drawing = drawingid

            row3.separator(factor=0.5, type="SPACE")

            row3.operator("bim.edit_sheet", icon="GREASEPENCIL", text="")
            row3.operator("bim.add_drawing_to_sheet", icon="IMAGE_PLANE", text="")
            row3.operator("bim.add_schedule_to_sheet", icon="PRESET_NEW", text="")
            row3.operator("bim.add_reference_to_sheet", icon="IMAGE_REFERENCE", text="")
            row3.operator("bim.open_layout", icon="CURRENT_FILE", text="")

            row3.separator(factor=0.5, type="SPACE")

            row3.operator("bim.select_all_sheets", icon="CHECKBOX_HLT", text="")
            row3.operator("bim.create_sheets", icon="OUTPUT", text="")
            row3.operator("bim.open_sheet", icon="HIDE_OFF", text="")

        self.layout.template_list("BIM_UL_sheets", "", self.props, "sheets", self.props, "active_sheet_index")
        self.layout.prop(self.props, "show_selected_sheets_only")


class BIM_PT_product_assignments(Panel):
    bl_label = "Product Assignments"
    bl_idname = "BIM_PT_product_assignments"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"
    bl_order = 1
    bl_parent_id = "BIM_PT_tab_object_metadata"

    @classmethod
    def poll(cls, context):
        if not tool.Ifc.get() or not context.active_object:
            return False
        element = tool.Ifc.get_entity(context.active_object)
        if not element:
            return False
        return element.is_a("IfcAnnotation")

    def draw(self, context):
        if not ProductAssignmentsData.is_loaded:
            ProductAssignmentsData.load()

        assert self.layout
        assert (obj := context.active_object)
        props = tool.Drawing.get_object_assigned_product_props(obj)

        if props.is_editing_product:
            row = self.layout.row(align=True)
            row.prop(props, "relating_product", text="")
            row.operator("bim.assign_selected_as_product", icon="OBJECT_DATA", text="")
            row.operator("bim.edit_assigned_product", icon="CHECKMARK", text="")
            row.operator("bim.disable_editing_assigned_product", icon="CANCEL", text="")
        else:
            row = self.layout.row(align=True)
            row.label(text=ProductAssignmentsData.data["relating_product"] or "No Relating Product", icon="OBJECT_DATA")
            row.operator("bim.enable_editing_assigned_product", icon="GREASEPENCIL", text="")
            col = row.column()
            col.operator("bim.select_assigned_product", icon="RESTRICT_SELECT_OFF", text="")
            col.enabled = bool(ProductAssignmentsData.data["relating_product"])


class BIM_MT_element_drawing_classes(bpy.types.Menu):
    bl_label = "Add Drawing Class"
    bl_idname = "BIM_MT_element_drawing_classes"

    def draw(self, context):
        assert self.layout
        for category, names in ELEMENT_CLASSES.items():
            self.layout.label(text=category)
            for name in names:
                self.layout.operator("bim.add_element_drawing_class", text=name).name = name
            self.layout.separator()
        self.layout.operator("bim.add_element_drawing_class", text="Custom Class...", icon="ADD").name = ""


class BIM_PT_element_drawing_classes(Panel):
    bl_label = "Drawing Classes"
    bl_idname = "BIM_PT_element_drawing_classes"
    bl_options = {"DEFAULT_CLOSED"}
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"
    bl_order = 2
    bl_parent_id = "BIM_PT_tab_object_metadata"

    @classmethod
    def poll(cls, context):
        if not tool.Ifc.get() or not context.active_object:
            return False
        return bool(tool.Ifc.get_entity(context.active_object))

    def draw(self, context):
        if not ElementClassesData.is_loaded:
            ElementClassesData.load()

        assert self.layout
        row = self.layout.row(align=True)
        row.menu("BIM_MT_element_drawing_classes", icon="ADD", text="Add Class")

        classes = ElementClassesData.data["classes"]
        if not classes:
            self.layout.label(text="No Classes Assigned", icon="BRUSH_DATA")
            return

        for name in classes:
            row = self.layout.row(align=True)
            row.label(text=name, icon="BRUSH_DATA")
            row.operator("bim.remove_element_drawing_class", icon="X", text="").name = name


def get_category_icon(category_name):
    """Get appropriate icon for each category"""
    icons = {
        "Basic": "OBJECT_DATA",
        "Attributes": "PROPERTIES",
        "Property Sets": "PROPERTIES",
        "Quantity Sets": "SNAP_VOLUME",
        "Type": "OUTLINER_OB_MESH",
        "Spatial": "HOME",
        "Parent": "FILE_PARENT",
        "Classification": "BOOKMARKS",
        "Groups": "GROUP",
        "Systems": "SYSTEM",
        "Zones": "MESH_CIRCLE",
        "Material": "MATERIAL",
        "Profiles": "MESH_DATA",
        "Coordinates": "EMPTY_ARROWS",
    }
    return icons.get(category_name, "DOT")


def get_current_product_for_element_values(obj: bpy.types.Object, literal_props) -> Optional[bpy.types.Object]:
    """Get the product to use for fetching element values - either explicitly set or assigned product"""
    if hasattr(literal_props, "product_used") and literal_props.product_used:
        return literal_props.product_used

    element = tool.Ifc.get_entity(obj)
    if element:
        return tool.Drawing.get_assigned_product(element) or obj
    return obj


def get_category_icon(category: str) -> str:
    """Get the icon for an element value category"""
    icons = {
        "Basic": "OBJECT_DATA",
        "Attributes": "PROPERTIES",
        "Property Sets": "ALIGN_JUSTIFY",
        "Quantity Sets": "SNAP_VOLUME",
        "Type": "FILE_VOLUME",
        "Spatial": "HOME",
        "Parent": "FILE_PARENT",
        "Classification": "BOOKMARKS",
        "Groups": "OUTLINER_COLLECTION",
        "Systems": "SYSTEM",
        "Zones": "MESH_CIRCLE",
        "Material": "MATERIAL",
        "Styles": "COLOR",
        "Profiles": "OUTLINER_DATA_CURVES",
        "Coordinates": "EMPTY_ARROWS",
        "Custom String": "SMALL_CAPS",
    }
    return icons.get(category, "DOT")


class BIM_PT_text(Panel):
    bl_label = "Text"
    bl_idname = "BIM_PT_text"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"
    bl_order = 0
    bl_parent_id = "BIM_PT_tab_object_metadata"

    @classmethod
    def poll(cls, context):
        if not tool.Ifc.get() or not context.active_object:
            return False
        element = tool.Ifc.get_entity(context.active_object)
        if not element:
            return False
        return tool.Drawing.is_annotation_object_type(element, ["TEXT", "TEXT_LEADER"])

    def draw_text_editing_ui(
        self: Union[bpy.types.Panel, bpy.types.Operator],
        context: bpy.types.Context,
        *,
        popup_mode: bool = False,
    ) -> None:
        # The method is also used in EditTextPopup.draw().
        assert self.layout
        obj = context.active_object
        assert obj
        props = tool.Drawing.get_text_props(obj)

        row = self.layout.row(align=True)

        if popup_mode:
            row.operator("bim.add_text_literal", icon="ADD", text="Add Literal")
        else:
            row.operator("bim.edit_text", icon="CHECKMARK")
            row.operator("bim.disable_editing_text", icon="CANCEL", text="")

        row = self.layout.row(align=True)
        row.prop(props, "font_size")
        row.operator("bim.copy_text_to_selection", text="", icon="COPYDOWN").attribute = "FONT_SIZE"
        row = self.layout.row()
        row.label(text="Alignment")
        row.prop(props, "align_horizontal", text="", expand=True)
        row.prop(props, "align_vertical", text="", expand=True)
        row.operator("bim.copy_text_to_selection", text="", icon="COPYDOWN").attribute = "ALIGNMENT"

        row = self.layout.row(align=True)
        row.prop(props, "newline_at")
        row.operator("bim.copy_text_to_selection", text="", icon="COPYDOWN").attribute = "WRAP_LENGTH"

        row = self.layout.row(align=True)
        row.prop(props, "symbol")
        if props.symbol == "CUSTOM SYMBOL":
            row = self.layout.row(align=True)
            row.prop(props, "custom_symbol", text="")
            select_op = row.operator("bim.select_similar_text_literal_value", text="", icon="RESTRICT_SELECT_OFF")
            select_op.literal_value = str(props.newline_at)
            select_op.attribute_type = "newline"
        row.operator("bim.copy_text_to_selection", text="", icon="COPYDOWN").attribute = "SYMBOL"

        row = self.layout.row(align=True)
        row.label(text="Literals:")
        row.operator("bim.copy_text_to_selection", text="", icon="COPYDOWN").attribute = "LITERALS"
        row.operator("bim.add_text_literal", icon="ADD", text="")

        for i, literal_props in enumerate(props.literals):
            box = self.layout.box()
            if len(literal_props.attributes):
                row = box.row(align=True)
                bonsai.bim.helper.draw_attribute(literal_props.attributes[0], row, enable_search=True)
                if i > 0:
                    row.operator("bim.order_text_literal_up", icon="TRIA_UP", text="").literal_prop_id = i
                if i < len(props.literals) - 1:
                    row.operator("bim.order_text_literal_down", icon="TRIA_DOWN", text="").literal_prop_id = i
                row.operator("bim.remove_text_literal", icon="X", text="").literal_prop_id = i

                expand_icon = "DOWNARROW_HLT" if getattr(literal_props, "show_element_values", False) else "RIGHTARROW"
                op = row.operator("bim.toggle_element_values_panel", icon=expand_icon, text="")
                op.literal_prop_id = i

                element = tool.Ifc.get_entity(obj)
                assigned_element = tool.Drawing.get_assigned_product(element) or element
                resolved_value = tool.Drawing.replace_text_literal_variables(
                    literal_props.attributes[0].string_value,
                    assigned_element,
                )
                row = box.row(align=True)
                row.label(text="CurrentValue:")
                row.label(text=str(resolved_value))

            # Show the element values panel if expanded
            if getattr(literal_props, "show_element_values", False):
                values_box = box.box()

                help_row = values_box.row(align=True)
                help_row.operator("bim.show_element_values_instructions", text="Instructions", icon="QUESTION")

                element_values_row = values_box.row(align=True)
                element_values_row.label(text="Element Values:", icon="PROPERTIES")
                element_values_row.prop(literal_props, "product_used", text="", icon="EYEDROPPER")

                current_product = get_current_product_for_element_values(obj, literal_props)

                product_name = (
                    current_product.name if (current_product and hasattr(current_product, "name")) else "Unknown"
                )
                source_row = values_box.row()
                source_row.label(text=f"Source: {product_name}", icon="OBJECT_DATA")

                element = tool.Ifc.get_entity(current_product) if current_product else None
                if element:
                    add_row = values_box.row(align=True)
                    add_row.prop(literal_props, "category_for_adding", text="")

                    op = add_row.operator("bim.add_element_value_row", text="Add Element", icon="ADD")
                    op.literal_prop_id = i

                    if len(literal_props.element_value_rows) > 0:
                        for row_idx, value_row in enumerate(literal_props.element_value_rows):
                            row = values_box.row(align=True)

                            is_custom_string = value_row.category == "Custom String"

                            if is_custom_string:
                                category_icon = get_category_icon(value_row.category)
                                row.prop(value_row, "element_key", text="", icon=category_icon)
                            else:
                                split = row.split(factor=0.25, align=True)

                                sep_col = split.row(align=True)
                                sep_col.prop(value_row, "separator", text="")

                                key_col = split.row(align=True)
                                category_icon = get_category_icon(value_row.category)
                                key_col.prop(value_row, "element_key", text="", icon=category_icon)

                                op = row.operator("bim.element_value_suggestions_popup", text="", icon="VIEWZOOM")
                                op.literal_prop_id = i
                                op.row_index = row_idx
                                op.category = value_row.category

                                op = row.operator("bim.format_element_value_row", text="", icon="SHADERFX")
                                op.literal_prop_id = i
                                op.row_index = row_idx

                            op = row.operator("bim.remove_element_value_row", text="", icon="X")
                            op.literal_prop_id = i
                            op.row_index = row_idx

                        apply_row = values_box.row()
                        apply_row.scale_y = 1.2
                        op = apply_row.operator(
                            "bim.apply_element_value_rows_to_literal", text="Apply to Literal", icon="CHECKMARK"
                        )
                        op.literal_prop_id = i
                else:
                    error_row = values_box.row()
                    error_row.label(text="Selected object has no IFC data", icon="ERROR")

            if len(literal_props.attributes) > 1:
                attr = literal_props.attributes[1]
                row = box.row(align=True)
                if getattr(attr, "data_type", None) == "enum" and getattr(attr, "enum_items", None):
                    row.prop(attr, "enum_value", text="Path")
                    select_value = attr.enum_value
                else:
                    row.prop(attr, "string_value", text="Path")
                    select_value = attr.string_value

            other_attributes = [a for a in literal_props.attributes[2:] if a.name != "BoxAlignment"]
            if other_attributes:
                bonsai.bim.helper.draw_attributes(other_attributes, box)

            row = box.row()
            row.label(text="Alignment")
            row.prop(literal_props, "align_horizontal", text="", expand=True)
            row.prop(literal_props, "align_vertical", text="", expand=True)

    def draw(self, context):
        obj = context.active_object
        assert obj
        props = tool.Drawing.get_text_props(obj)

        if props.is_editing:
            return self.draw_text_editing_ui(context)
        text_data = DecoratorData.get_text_data(obj)

        row = self.layout.row()
        row.operator("bim.enable_editing_text", icon="GREASEPENCIL")

        row = self.layout.row(align=True)
        row.label(text="FontSize")
        click_op = row.operator("bim.select_similar_text_literal_value", text=str(text_data["FontSize"]), emboss=False)
        click_op.literal_value = str(text_data["FontSize"])
        click_op.attribute_type = "font_size"
        click_op.display_text = str(text_data["FontSize"])

        row = self.layout.row(align=True)
        row.label(text="Newline_At")
        click_op = row.operator(
            "bim.select_similar_text_literal_value", text=str(text_data["Newline_At"]), emboss=False
        )
        click_op.literal_value = str(text_data["Newline_At"])
        click_op.attribute_type = "newline"
        click_op.display_text = str(text_data["Newline_At"])

        for i, literal_data in enumerate(text_data["Literals"]):
            box = self.layout.box()

            # Combine both approaches: clickable attributes from PR #7292 and display from PR #7106
            for attribute in literal_data:
                row = box.row(align=True)
                row.label(text=attribute)
                click_op = row.operator(
                    "bim.select_similar_text_literal_value",
                    text=str(literal_data[attribute]),
                    emboss=False,
                )
                click_op.literal_value = str(literal_data[attribute])
                click_op.literal_index = i
                if attribute == "Literal":
                    click_op.attribute_type = "literal"
                elif attribute == "Path":
                    click_op.attribute_type = "path"
                elif attribute == "BoxAlignment":
                    click_op.attribute_type = "box_alignment"
                else:
                    click_op.attribute_type = "text"
                click_op.display_text = str(literal_data[attribute])


class BIM_UL_drawinglist(bpy.types.UIList):
    def draw_item(
        self,
        context,
        layout: bpy.types.UILayout,
        data: DocProperties,
        item: Drawing,
        icon,
        active_data,
        active_propname,
    ):
        if not item:
            layout.label(text="", translate=False)
            return

        if item.is_drawing:
            row = layout.row(align=True)
            row.label(text="", icon="BLANK1")
            selected_icon = "CHECKBOX_HLT" if item.is_selected else "CHECKBOX_DEHLT"
            row.prop(item, "is_selected", text="", icon=selected_icon, emboss=False)
            row.separator(factor=0.5, type="SPACE")
            row.prop(item, "name", text="", emboss=False)
            row.separator(factor=0.25, type="SPACE")
            self.props = tool.Drawing.get_document_props()
            if (
                self.props.drawings
                and self.props.active_drawing_id
                and item.ifc_definition_id == self.props.active_drawing_id
            ):
                row.operator(
                    "bim.activate_drawing", text="", icon="VIEW_CAMERA", emboss=True, depress=True
                ).drawing = item.ifc_definition_id
            else:
                row.operator(
                    "bim.activate_drawing", text="", icon="VIEW_CAMERA_UNSELECTED", emboss=False
                ).drawing = item.ifc_definition_id
        else:
            # Give category headers a distinct inset background so they stand out from drawing rows.
            box = layout.box()
            row = box.row(align=True)
            if item.target_view == "PLAN_VIEW":
                icon = "UV_FACESEL"
            elif item.target_view == "ELEVATION_VIEW":
                icon = "UV_VERTEXSEL"
            elif item.target_view == "SECTION_VIEW":
                icon = "UV_EDGESEL"
            elif item.target_view == "REFLECTED_PLAN_VIEW":
                icon = "XRAY"
            elif item.target_view == "MODEL_VIEW":
                icon = "SNAP_VOLUME"
            else:
                icon = "CLIPUV_HLT"
            if item.is_expanded:
                op = row.operator("bim.toggle_target_view", text="", emboss=False, icon="DISCLOSURE_TRI_DOWN")
                op.target_view = item.target_view
                op.option = "CONTRACT"
            else:
                op = row.operator("bim.toggle_target_view", text="", emboss=False, icon="DISCLOSURE_TRI_RIGHT")
                op.target_view = item.target_view
                op.option = "EXPAND"
            group = tool.Drawing.get_visible_drawings_in_category(item.target_view)
            all_selected = bool(group) and all(d.is_selected for d in group)
            row.operator(
                "bim.toggle_drawing_category_selection",
                text="",
                icon="CHECKBOX_HLT" if all_selected else "CHECKBOX_DEHLT",
                emboss=False,
            ).target_view = item.target_view
            row.separator(factor=0.5, type="SPACE")
            # Clicking the header name toggles expand/contract, same as the disclosure triangle.
            op = row.operator("bim.toggle_target_view", text=item.name, icon=icon, emboss=False)
            op.target_view = item.target_view
            op.option = "CONTRACT" if item.is_expanded else "EXPAND"

    def filter_items(self, context, data: DocProperties, propname: str):
        drawings = getattr(data, propname)
        helper_funcs = bpy.types.UI_UL_list

        flt_flags = []
        flt_neworder = []

        if self.filter_name:
            flt_flags = helper_funcs.filter_items_by_name(
                self.filter_name,
                self.bitflag_filter_item,
                drawings,
                "name",
                reverse=self.use_filter_sort_reverse,
            )
        if not flt_flags:
            flt_flags = [self.bitflag_filter_item] * len(drawings)

        props = tool.Drawing.get_document_props()
        if props.show_drawings_on_sheets_only:
            ifc_file = tool.Ifc.get()
            sheeted_ids = tool.Drawing.get_sheeted_drawing_ids()
            # Target view headers are only shown if they contain a sheeted drawing.
            sheeted_target_views = {
                tool.Drawing.get_drawing_target_view(ifc_file.by_id(drawing_id)) for drawing_id in sheeted_ids
            }
            for i, item in enumerate(drawings):
                if item.is_drawing:
                    is_visible = item.ifc_definition_id in sheeted_ids
                else:
                    is_visible = item.target_view in sheeted_target_views
                if not is_visible:
                    flt_flags[i] &= ~self.bitflag_filter_item

        if props.show_selected_drawings_only:
            # Headers stay visible when collapsed or when they contain a selected drawing.
            header_index = None
            header_has_selected = False
            for i, item in enumerate(drawings):
                if item.is_drawing:
                    if item.is_selected:
                        header_has_selected = True
                    else:
                        flt_flags[i] &= ~self.bitflag_filter_item
                    continue
                if header_index is not None and not header_has_selected:
                    flt_flags[header_index] &= ~self.bitflag_filter_item
                header_index = i if item.is_expanded else None
                header_has_selected = False
            if header_index is not None and not header_has_selected:
                flt_flags[header_index] &= ~self.bitflag_filter_item

        return flt_flags, flt_neworder


class BIM_UL_sheets(bpy.types.UIList):
    def draw_item(
        self,
        context,
        layout: bpy.types.UILayout,
        data: DocProperties,
        item: Sheet,
        icon,
        active_data,
        active_propname,
    ) -> None:
        if not item:
            layout.label(text="", translate=False)
            return

        row = layout.row(align=True)
        if item.is_sheet:
            if item.is_expanded:
                row.operator(
                    "bim.contract_sheet", text="", emboss=False, icon="DISCLOSURE_TRI_DOWN"
                ).sheet = item.ifc_definition_id
            else:
                row.operator(
                    "bim.expand_sheet", text="", emboss=False, icon="DISCLOSURE_TRI_RIGHT"
                ).sheet = item.ifc_definition_id

            selected_icon = "CHECKBOX_HLT" if item.is_selected else "CHECKBOX_DEHLT"
            row.prop(item, "is_selected", text="", icon=selected_icon, emboss=False)

            row.label(text=f"{item.identification} - {item.name}")
        else:
            row.label(text="", icon="BLANK1")
            if item.reference_type == "DRAWING":
                row.label(text="", icon="IMAGE_DATA")
            elif item.reference_type == "SCHEDULE":
                row.label(text="", icon="PRESET")
            elif item.reference_type == "TITLEBLOCK":
                row.label(text="", icon="MENU_PANEL")
            elif item.reference_type == "REVISION":
                row.label(text="", icon="RECOVER_LAST")
            elif item.reference_type == "REFERENCE":
                row.label(text="", icon="IMAGE_REFERENCE")

            if item.identification:
                name = f"{item.identification} - {item.name or 'Unnamed'}"
            else:
                name = item.name or "Unnamed"
            row.label(text=name)

    def draw_filter(self, context, layout):
        # We only need filtering, not reordering for sheets.
        row = layout.row(align=True)
        row.prop(self, "filter_name", text="")
        row.prop(self, "use_filter_invert", text="", icon="ARROW_LEFTRIGHT")

    def filter_items(self, context, data, property):
        flt_flags = []
        flt_neworder = []

        if self.filter_name:
            filter_name = self.filter_name.lower()
            active_sheet = None
            active_sheet_index = None
            for sheet in data.sheets:
                if sheet.is_sheet:
                    active_sheet = sheet
                    active_sheet_index = len(flt_flags)
                if filter_name in sheet.name.lower() or filter_name in sheet.identification.lower():
                    flt_flags.append(self.bitflag_filter_item)
                    if not sheet.is_sheet:
                        assert active_sheet_index is not None
                        flt_flags[active_sheet_index] = self.bitflag_filter_item
                else:
                    flt_flags.append(0)

        if data.show_selected_sheets_only:
            if not flt_flags:
                flt_flags = [self.bitflag_filter_item] * len(data.sheets)
            # References are shown only under a selected sheet.
            sheet_is_selected = False
            for i, sheet in enumerate(data.sheets):
                if sheet.is_sheet:
                    sheet_is_selected = sheet.is_selected
                if not sheet_is_selected:
                    flt_flags[i] &= ~self.bitflag_filter_item

        return flt_flags, flt_neworder


def add_object_button(self, context):
    self.layout.operator("bim.add_reference_image", icon="TEXTURE", text="IFC Reference Image")
