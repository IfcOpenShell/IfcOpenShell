# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2023 @Andrej730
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


import os
from functools import partial

import bpy
import ifcopenshell.api.group
import ifcopenshell.util.element
import ifcopenshell.util.representation
from bpy.types import WorkSpaceTool

import bonsai.core.drawing as core
import bonsai.core.geometry
import bonsai.core.type
import bonsai.tool as tool
from bonsai.bim.helper import prop_with_search
from bonsai.bim.module.drawing.data import AnnotationData, DecoratorData


class LaunchAnnotationTypeManager(bpy.types.Operator):
    bl_idname = "bim.launch_annotation_type_manager"
    bl_label = "Launch Annotation Type Manager"
    bl_options = {"REGISTER"}
    bl_description = "Manage annotation types and templates"

    def execute(self, context):
        return {"FINISHED"}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=550)

    def draw(self, context):
        if not AnnotationData.is_loaded:
            AnnotationData.load()

        props = tool.Drawing.get_annotation_props()

        columns = self.layout.column_flow(columns=3)
        row = columns.row()
        row.alignment = "LEFT"
        row.label(text=f"{len(AnnotationData.data['relating_types'])} Types", icon="FILE_VOLUME")

        row = columns.row(align=True)
        row.alignment = "CENTER"
        # In case you want something here in the future

        row = columns.row(align=True)
        row.alignment = "RIGHT"
        # In case you want something here in the future

        if props.is_adding_type:
            row = self.layout.row()
            box = row.box()
            row = box.row()
            row.prop(props, "type_name")
            row = box.row()
            row.prop(props, "create_representation_for_type", text="Geometric Type")
            row = box.row(align=True)
            row.operator("bim.add_annotation_type", icon="CHECKMARK", text="Save New Type")
            row.operator("bim.disable_add_annotation_type", icon="CANCEL", text="")
        else:
            row = self.layout.row()
            row.operator("bim.enable_add_annotation_type", icon="ADD", text="Create New Type")

        flow = self.layout.grid_flow(row_major=True, columns=3, even_columns=True, even_rows=True, align=True)

        for relating_type in AnnotationData.data["relating_types"]:
            outer_col = flow.column()
            box = outer_col.box()

            row = box.row()
            row.alignment = "CENTER"
            row.label(text=relating_type["name"], icon="FILE_3D")

            row = box.row()
            row.alignment = "CENTER"
            row.label(text=relating_type["description"])

            row = box.row(align=True)

            op = row.operator("bim.select_type", icon="OBJECT_DATA")
            op.relating_type = relating_type["id"]
            op = row.operator("bim.rename_type", icon="GREASEPENCIL", text="")
            op.element = relating_type["id"]
            op = row.operator("bim.duplicate_type", icon="DUPLICATE", text="")
            op.element = relating_type["id"]
            op = row.operator("bim.remove_type", icon="X", text="")
            op.element = relating_type["id"]


class AnnotationTool(WorkSpaceTool):
    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"

    bl_idname = "bim.annotation_tool"
    bl_label = "Annotation Tool"
    bl_description = "Gives you Annotation related superpowers"
    bl_icon = os.path.join(os.path.dirname(__file__), "ops.authoring.annotation")
    bl_widget = None
    bl_keymap = (
        # Before view3d.select: tool keymaps take priority over the addon keymap
        # where ClickNearestDimensionAnchor is also registered.
        ("bim.click_nearest_dimension_anchor", {"type": "LEFTMOUSE", "value": "PRESS"}, None),
    ) + tool.Blender.get_default_selection_keypmap() + (
        ("bim.annotation_hotkey", {"type": "A", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_A")]}),
        ("bim.annotation_hotkey", {"type": "C", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_C")]}),
        ("bim.annotation_hotkey", {"type": "E", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_E")]}),
        ("bim.annotation_hotkey", {"type": "F", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_F")]}),
        ("bim.annotation_hotkey", {"type": "G", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_G")]}),
        ("bim.annotation_hotkey", {"type": "K", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_K")]}),
        ("bim.annotation_hotkey", {"type": "M", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_M")]}),
        ("bim.annotation_hotkey", {"type": "O", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_O")]}),
        ("bim.annotation_hotkey", {"type": "Q", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_Q")]}),
        ("bim.annotation_hotkey", {"type": "R", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_R")]}),
        ("bim.annotation_hotkey", {"type": "T", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_T")]}),
        ("bim.annotation_hotkey", {"type": "V", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_V")]}),
        ("bim.annotation_hotkey", {"type": "X", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_X")]}),
        ("bim.annotation_hotkey", {"type": "Y", "value": "PRESS", "shift": True}, {"properties": [("hotkey", "S_Y")]}),
        ("bim.annotation_hotkey", {"type": "D", "value": "PRESS", "alt": True}, {"properties": [("hotkey", "A_D")]}),
        ("bim.annotation_hotkey", {"type": "E", "value": "PRESS", "alt": True}, {"properties": [("hotkey", "A_E")]}),
        ("bim.annotation_hotkey", {"type": "O", "value": "PRESS", "alt": True}, {"properties": [("hotkey", "A_O")]}),
    )

    def draw_settings(context, layout, ws_tool):
        # Unlike operators, Blender doesn't treat workspace tools as a class, so we'll create our own.
        AnnotationToolUI.draw(context, layout)


add_layout_hotkey_operator = partial(
    tool.Blender.add_layout_hotkey_operator, tool_name="annotation", module_name=__name__
)


# TODO: move to operator
def create_annotation_occurrence(context):
    props = tool.Drawing.get_annotation_props()
    ifc_file = tool.Ifc.get()
    relating_type = ifc_file.by_id(int(props.relating_type_id))
    object_type = props.object_type

    drawing = tool.Ifc.get_entity(context.scene.camera)
    assert drawing
    obj = tool.Drawing.create_annotation_object(drawing, object_type)
    obj.name = relating_type.Name
    ifc_context = tool.Drawing.get_annotation_context(tool.Drawing.get_drawing_target_view(drawing), object_type)
    assert ifc_context
    relating_type_rep = tool.Drawing.get_annotation_representation(relating_type)
    element = tool.Drawing.run_root_assign_class(
        obj=obj,
        ifc_class="IfcAnnotation",
        predefined_type=object_type,
        should_add_representation=not relating_type_rep,
        context=ifc_context,
        ifc_representation_class=tool.Drawing.get_ifc_representation_class(object_type),
    )
    assert element

    bonsai.core.type.assign_type(tool.Ifc, tool.Model, tool.Type, element=element, type=relating_type)

    ifcopenshell.api.group.assign_group(ifc_file, group=tool.Drawing.get_drawing_group(drawing), products=[element])
    tool.Collector.assign(obj)

    if relating_type_rep is None and props.object_type == "IMAGE":
        bpy.ops.bim.add_reference_image("INVOKE_DEFAULT", use_existing_object_by_name=obj.name)

    if representation := ifcopenshell.util.representation.get_representation(element, ifc_context):
        bonsai.core.geometry.switch_representation(
            tool.Ifc,
            tool.Geometry,
            obj=obj,
            representation=representation,
        )

    if obj.data and not relating_type_rep:
        tool.Drawing.enable_editing(obj)


class AnnotationToolUI:
    layout: bpy.types.UILayout

    @classmethod
    def draw(cls, context, layout):
        cls.layout = layout
        cls.props = tool.Drawing.get_annotation_props()

        row = cls.layout.row(align=True)
        if not tool.Ifc.get():
            row.label(text="No IFC Project", icon="ERROR")
            return

        drawing = tool.Ifc.get_entity(context.scene.camera)
        if not drawing:
            row.label(text="No Active Drawing", icon="ERROR")
            return

        if not AnnotationData.is_loaded:
            AnnotationData.load()

        cls.draw_type_selection_interface()

        if context.active_object and context.selected_objects:
            cls.draw_edit_object_interface(context)
        cls.draw_create_object_interface()

    @classmethod
    def draw_create_object_interface(cls):
        row = cls.layout.row(align=True)
        props = tool.Drawing.get_document_props()
        row.prop(props, "should_draw_decorations", text="Viewport Annotations")

    _DIMENSION_TYPES = frozenset(("DIMENSION", "RADIUS", "DIAMETER", "ANGLE"))
    _ELEVATION_TYPES = frozenset(("SECTION_LEVEL", "PLAN_LEVEL"))

    @classmethod
    def draw_edit_object_interface(cls, context):
        obj = bpy.context.active_object
        if tool.Ifc.get_entity(obj) and DecoratorData.get_text_data(obj):
            add_layout_hotkey_operator(cls.layout, "Edit Text", "S_E", "")
        if bpy.ops.bim.copy_annotation_to_drawing.poll():
            row = cls.layout.row(align=True)
            row.operator("bim.copy_annotation_to_drawing", icon="PASTEDOWN", text="Copy To Drawing")
        if bpy.ops.bim.move_annotations_to_depth.poll():
            row = cls.layout.row(align=True)
            row.operator("bim.move_annotations_to_depth", icon="EMPTY_SINGLE_ARROW", text="Move To Annotation Depth")

        obj = context.active_object
        element = tool.Ifc.get_entity(obj) if obj else None
        if element and element.is_a("IfcAnnotation"):
            ptype = ifcopenshell.util.element.get_predefined_type(element)
            if ptype in cls._DIMENSION_TYPES:
                cls.layout.separator()
                ann_props = tool.Drawing.get_annotation_props()
                if ann_props.force_perpendicular_to_face:
                    row = cls.layout.row(align=True)
                    row.prop(ann_props, "line_position")
                cls.layout.separator()
                row = cls.layout.row(align=True)
                op = row.operator("bim.regenerate_dimensions", icon="FILE_REFRESH", text="Regenerate")
                op.active_only = True

        obj = context.active_object
        element = tool.Ifc.get_entity(obj) if obj else None
        if element and element.is_a("IfcAnnotation"):
            ptype = ifcopenshell.util.element.get_predefined_type(element)
            if ptype in cls._DIMENSION_TYPES:
                cls.layout.separator()
                ann_props = tool.Drawing.get_annotation_props()
                if ann_props.force_perpendicular_to_face:
                    row = cls.layout.row(align=True)
                    row.prop(ann_props, "line_position")
                cls.layout.separator()
                row = cls.layout.row(align=True)
                op = row.operator("bim.regenerate_dimensions", icon="FILE_REFRESH", text="Regenerate")
                op.active_only = True

                pset = ifcopenshell.util.element.get_pset(element, "BBIM_Dimension")
                if pset and pset.get("Anchors"):
                    row = cls.layout.row(align=True)
                    row.operator("bim.bake_parametric_dimension", text="Bake to Static", icon="UNLINKED")
                else:
                    row = cls.layout.row(align=True)
                    row.operator("bim.make_dimension_parametric", text="Make Parametric", icon="LINKED")
            elif ptype in cls._ELEVATION_TYPES:
                cls.layout.separator()
                pset = ifcopenshell.util.element.get_pset(element, "BBIM_Dimension")
                if pset and pset.get("Anchors"):
                    row = cls.layout.row(align=True)
                    op = row.operator("bim.regenerate_dimensions", icon="FILE_REFRESH", text="Regenerate")
                    op.active_only = True
                    row = cls.layout.row(align=True)
                    row.operator("bim.bake_parametric_dimension", text="Bake to Static", icon="UNLINKED")
                else:
                    row = cls.layout.row(align=True)
                    row.operator("bim.make_dimension_parametric", text="Make Parametric", icon="LINKED")

    @classmethod
    def draw_type_selection_interface(cls):
        # shared by both sidebar and header
        object_type = cls.props.object_type
        row = cls.layout.row(align=True)
        row.label(text="", icon="FILE_VOLUME")
        prop_with_search(row, cls.props, "object_type", text="")

        row = cls.layout.row(align=True)
        row.label(text="", icon="FILE_3D")
        prop_with_search(
            row,
            cls.props,
            "relating_type_id",
            text="",
            enable_relating_type_suggestions=True,
            search_threshold=0,
        )
        row.operator("bim.launch_annotation_type_manager", icon=tool.Blender.TYPE_MANAGER_ICON, text="")

        add_layout_hotkey_operator(cls.layout, "Add", "S_A", "Create a new annotation")

        _DIMENSION_TYPES = {"DIMENSION", "RADIUS", "DIAMETER", "ANGLE"}
        if object_type in _DIMENSION_TYPES:
            row = cls.layout.row(align=True)
            row.prop(cls.props, "force_perpendicular_to_face")
            row = cls.layout.row(align=True)
            row.prop(cls.props, "force_parallel_to_face")

        if object_type in ("ELEVATION", "SECTION"):
            row = cls.layout.row(align=True)
            row.prop(cls.props, "is_manual_reference")

        if object_type in tool.Drawing.ANNOTATION_TYPES_SUPPORT_SETUP:
            row = cls.layout.row(align=True)
            row.label(text="", icon="DRIVER_ROTATIONAL_DIFFERENCE")
            row.prop(cls.props, "tag_rotation_mode", text="")
            add_layout_hotkey_operator(
                cls.layout,
                "Bulk Tag",
                "S_T",
                "Create new annotations and automatically adjust them to the selected objects",
            )
            add_layout_hotkey_operator(
                cls.layout, "Readjust", "S_G", "Readjust tags based on the products they are assigned to"
            )
            row = cls.layout.row(align=True)
            props = tool.Drawing.get_document_props()
            row.operator("bim.filter_selected_objects_if_intersected_by_camera", text="Filter by Camera")


class Hotkey(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.annotation_hotkey"
    bl_label = ""
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}
    hotkey: bpy.props.StringProperty()
    description: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return tool.Ifc.get()

    @classmethod
    def description(cls, context, operator):
        return operator.description or ""

    def _execute(self, context):
        if not (camera := context.scene.camera) or not tool.Ifc.get_entity(camera):
            self.report({"ERROR"}, "No drawing active for annotation hotkeys.")
            return {"CANCELLED"}

        self.props = tool.Drawing.get_annotation_props()
        getattr(self, f"hotkey_{self.hotkey}")()

    def invoke(self, context, event):
        # https://blender.stackexchange.com/questions/276035/how-do-i-make-operators-remember-their-property-values-when-called-from-a-hotkey
        self.props = tool.Drawing.get_annotation_props()
        return self.execute(context)

    def draw(self, context):
        pass

    def hotkey_S_T(self):
        props = tool.Drawing.get_annotation_props()
        object_type = props.object_type

        if object_type not in tool.Drawing.ANNOTATION_TYPES_SUPPORT_SETUP:
            self.report({"ERROR"}, f"Annotation type {object_type} is not supported for tagging.")
            return

        related_objects = bpy.context.selected_objects
        created_objects = []

        for related_object in related_objects:
            obj = core.add_annotation(
                tool.Ifc,
                tool.Collector,
                tool.Drawing,
                drawing=tool.Ifc.get_entity(bpy.context.scene.camera),
                object_type=object_type,
                relating_type=(
                    tool.Ifc.get().by_id(int(props.relating_type_id)) if props.relating_type_id != "0" else None
                ),
                enable_editing=False,
            )
            tool.Drawing.setup_annotation_object(obj, object_type, related_object, props.tag_rotation_mode)
            created_objects.append(obj)

        # Select the created annotation objects
        bpy.ops.object.select_all(action="DESELECT")
        for obj in created_objects:
            obj.select_set(True)
        if created_objects:
            bpy.context.view_layer.objects.active = created_objects[-1]

    _PARAMETRIC_DIMENSION_TYPES = frozenset(
        ("DIMENSION", "RADIUS", "DIAMETER", "ANGLE")
    )
    _ELEVATION_TYPES = frozenset(("SECTION_LEVEL", "PLAN_LEVEL"))

    def hotkey_S_A(self):
        props = tool.Drawing.get_annotation_props()
        if props.object_type in self._PARAMETRIC_DIMENSION_TYPES:
            if bpy.ops.bim.draw_parametric_dimension.poll():
                bpy.ops.bim.draw_parametric_dimension("INVOKE_DEFAULT")
        elif props.object_type in self._ELEVATION_TYPES:
            if bpy.ops.bim.add_elevation_annotation.poll():
                bpy.ops.bim.add_elevation_annotation("INVOKE_DEFAULT")
        elif bpy.ops.bim.add_annotation.poll():
            bpy.ops.bim.add_annotation("INVOKE_DEFAULT")

    def hotkey_S_E(self):
        if not bpy.context.active_object:
            return

        if DecoratorData.get_text_data(bpy.context.active_object):
            bpy.ops.bim.edit_text_popup()

    def hotkey_S_G(self):
        for obj in bpy.context.selected_objects:
            element = tool.Ifc.get_entity(obj)
            if not element or not element.is_a("IfcAnnotation"):
                continue

            annotation_type = ifcopenshell.util.element.get_predefined_type(element)
            if annotation_type not in tool.Drawing.ANNOTATION_TYPES_SUPPORT_SETUP:
                self.report({"ERROR"}, f"Annotation type {annotation_type} is not supported for readjustment.")
                continue

            related_product = tool.Drawing.get_assigned_product(element)
            if not related_product:
                self.report({"ERROR"}, "Selected annotation has no product assigned.")
                continue
            related_object = tool.Ifc.get_object(related_product)

            rotation_mode = tool.Drawing.get_annotation_props().tag_rotation_mode
            tool.Drawing.setup_annotation_object(obj, annotation_type, related_object, rotation_mode)
