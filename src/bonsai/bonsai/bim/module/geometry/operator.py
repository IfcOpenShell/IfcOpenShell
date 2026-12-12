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

from collections.abc import Sequence
from time import time
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    NamedTuple,
    Union,
    assert_never,
    get_args,
)

import bmesh
import bpy
import ifcopenshell
import ifcopenshell.api.boundary
import ifcopenshell.api.drawing
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.layer
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.style
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.shape_builder
import ifcopenshell.util.unit
import numpy as np
import numpy.typing as npt
from ifcopenshell.util.shape_builder import ShapeBuilder
from mathutils import Matrix, Quaternion, Vector

import bonsai.bim.handler
import bonsai.core.aggregate
import bonsai.core.drawing
import bonsai.core.geometry
import bonsai.core.geometry as core
import bonsai.core.nest
import bonsai.core.root
import bonsai.core.spatial
import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from bonsai.bim.module.model import preview_base
from bonsai.bim.module.model.decorator import ProfileDecorator

if TYPE_CHECKING:
    from bpy.stub_internal import rna_enums

    from bonsai.bim.module.geometry.prop import BIMObjectGeometryProperties


class EditObjectPlacement(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.edit_object_placement"
    bl_label = "Edit Object Placement"
    bl_description = (
        "Write selected objects placements to IFC.\n"
        "A star in the operator name indicates that active object placement in IFC is not yet synced with Blender"
    )
    bl_options = {"REGISTER", "UNDO"}
    obj: bpy.props.StringProperty()

    def _execute(self, context):
        objs = [bpy.data.objects.get(self.obj)] if self.obj else context.selected_objects
        for obj in objs:
            core.edit_object_placement(tool.Ifc, tool.Geometry, tool.Surveyor, obj=obj)


class OverrideMeshSeparate(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.override_mesh_separate"
    bl_label = "IFC Mesh Separate"
    blender_op = bpy.ops.mesh.separate.get_rna_type()  # ty: ignore[missing-argument]
    bl_description = blender_op.description + ".\nAlso makes sure changes are in sync with IFC."
    bl_options = {"REGISTER", "UNDO"}
    blender_type_prop = blender_op.properties["type"]
    type: bpy.props.EnumProperty(
        name=blender_type_prop.name,
        default=blender_type_prop.default,
        items=[(i.identifier, i.name, i.description) for i in blender_type_prop.enum_items],
        options={"SKIP_SAVE"},
    )

    if TYPE_CHECKING:
        type: Any

    @classmethod
    def poll(cls, context):
        if not context.selected_editable_objects:
            cls.poll_message_set("No editable objects are selected.")
            return False
        return True

    def invoke(self, context, event):
        if "type" not in self.properties:
            return bpy.ops.wm.call_menu(name="BIM_MT_hotkey_separate")
        return self.execute(context)

    def _execute(self, context):
        if not tool.Ifc.get():
            return bpy.ops.mesh.separate(type=self.type)
        elif context.mode == "EDIT_MESH":
            if any(tool.Ifc.get_entity(obj) for obj in context.objects_in_mode):
                self.report({"WARNING"}, "IFC Separate is not yet supported for EDIT mode with IFC elements.")
                return {"CANCELLED"}
            if any(tool.Geometry.is_representation_item(obj) for obj in context.objects_in_mode):
                return self.separate_edited_items(context)
            return bpy.ops.mesh.separate(type=self.type)

        if self.type == "SELECTED":
            self.report({"ERROR"}, "Separate by selection requires 'EDIT_MESH' mode.")
            return {"CANCELLED"}

        non_ifc_objects: list[bpy.types.Object] = []

        selected_objects = context.selected_editable_objects
        bpy.ops.object.select_all(action="DESELECT")

        should_reload_representation = False
        for obj in selected_objects:
            if tool.Geometry.is_representation_item(obj):
                res = self.separate_item(context, obj)
                should_reload_representation |= res
            elif element := tool.Ifc.get_entity(obj):
                self.separate_element(context, element, obj)
            else:
                non_ifc_objects.append(obj)
            bpy.ops.object.select_all(action="DESELECT")

        if should_reload_representation:
            rep_obj = tool.Geometry.get_geometry_props().representation_obj
            assert rep_obj
            tool.Geometry.reload_representation(rep_obj)
            tool.Root.reload_item_decorator()

        if non_ifc_objects:
            with context.temp_override(selected_editable_objects=non_ifc_objects):
                bpy.ops.mesh.separate(type=self.type)

    def separate_item(self, context: bpy.types.Context, obj: bpy.types.Object) -> bool:
        """
        :return: True if item was changed and ``representation_obj`` should be reloaded.
        """
        tool.Blender.set_active_object(obj)
        item = tool.Geometry.get_active_representation(obj)
        representation_obj = tool.Geometry.get_geometry_props().representation_obj
        assert item and representation_obj
        assert (element := tool.Ifc.get_entity(representation_obj))

        if tool.Geometry.is_meshlike_item(item):
            gprops = tool.Geometry.get_geometry_props()
            bpy.ops.mesh.separate(type=self.type)
            # Nothing got separated.
            if len(context.selected_objects) == 1:
                return False

            # Every part, the original object's included, becomes a new item like the one it came from
            index = next(i for i, item_obj in enumerate(gprops.item_objs) if item_obj.obj == obj)
            gprops.item_objs.remove(index)
            for obj_ in context.selected_objects:
                obj_.show_in_front = True
                tool.Geometry.lock_object(obj_)
                tool.Geometry.add_meshlike_item_from_object(obj_, item)
            tool.Geometry.remove_representation_item(item, element)
            return True
        elif self.type == "LOOSE" and tool.Geometry.is_separable_profile_item(item):
            # Each of a composite profile's sub-profiles is a loose part
            if not (new_items := tool.Geometry.split_profile_item(item)):
                return False
            tool.Geometry.import_item(obj)
            new_objs = [tool.Geometry.create_item_object(new_item, obj) for new_item in new_items]
            for obj_ in [obj] + new_objs:
                obj_.select_set(True)
            return True
        else:
            self.report({"INFO"}, f"Separating an {item.is_a()} is not supported")
            return False

    def separate_edited_items(self, context: bpy.types.Context) -> set[str]:
        """Separate the items in edit mode, after saving their edits: their selection, loose parts or materials."""
        names = [o.name for o in context.objects_in_mode if tool.Geometry.is_representation_item(o)]

        # A profile's selected loops are taken out while it's still a profile, so leaving edit mode saves the rest
        split_profiles: list[tuple[str, ifcopenshell.entity_instance, Union[ifcopenshell.entity_instance, None]]] = []
        if self.type == "SELECTED":
            for name in names:
                obj = bpy.data.objects[name]
                item = tool.Geometry.get_active_representation(obj)
                if not (item and tool.Geometry.is_separable_profile_item(item)):
                    continue
                result = tool.Geometry.split_off_selected_profile_loops(obj)
                if isinstance(result, str):
                    self.report({"ERROR"}, result)
                    return {"CANCELLED"}
                elif result:
                    split_profiles.append((name, *result))

        # Leave edit mode the usual way, which saves the edits and keeps the selection
        bpy.ops.bim.override_mode_set_object("INVOKE_DEFAULT")
        if context.mode == "EDIT_MESH":
            return {"CANCELLED"}  # An edit couldn't be saved, and its error was shown
        objs = [obj for name in names if (obj := bpy.data.objects.get(name))]
        rep_obj = tool.Geometry.get_geometry_props().representation_obj
        assert rep_obj

        new_objs: list[bpy.types.Object] = []
        if self.type == "SELECTED":
            split_names = {name for name, *_ in split_profiles}
            for name, profile, position in split_profiles:
                obj = bpy.data.objects[name]
                item = tool.Geometry.get_active_representation(obj)
                assert item
                new_item = tool.Geometry.add_extrusion_like(item, profile, position)
                new_objs.append(tool.Geometry.create_item_object(new_item, obj))
            for obj in objs:
                item = tool.Geometry.get_active_representation(obj)
                if item and tool.Geometry.is_separable_item(item):
                    if new_obj := tool.Geometry.separate_selected_faces(obj):
                        new_objs.append(new_obj)
                elif item and obj.name not in split_names and not tool.Geometry.is_separable_profile_item(item):
                    self.report({"INFO"}, f"Separating an {item.is_a()} by selection is not supported")
            if not new_objs:
                self.report(
                    {"WARNING"},
                    "Select some, but not all, of a mesh item's faces or a profile's loops to separate them",
                )
                return {"FINISHED"}
        else:
            is_separated = False
            for obj in objs:
                bpy.ops.object.select_all(action="DESELECT")
                is_separated |= self.separate_item(context, obj)
                new_objs.extend(context.selected_objects)
            if not is_separated:
                return {"FINISHED"}

        tool.Geometry.reload_representation(rep_obj)
        tool.Root.reload_item_decorator()
        tool.Blender.set_objects_selection(context, new_objs[-1], new_objs, clear_previous_selection=True)
        if tool.Geometry.get_object_geometry_props(rep_obj).is_editing:
            tool.Geometry.enable_editing_representation_items(rep_obj)
        return {"FINISHED"}

    def separate_element(
        self, context: bpy.types.Context, element: ifcopenshell.entity_instance, obj: bpy.types.Object
    ) -> None:
        # You cannot separate meshes if the representation is mapped.
        relating_type = tool.Root.get_element_type(element)
        tool.Blender.set_active_object(obj)
        if relating_type and tool.Root.does_type_have_representations(relating_type):
            # We toggle edit mode to ensure that once representations are
            # unmapped, our Blender mesh only has a single user.
            tool.Blender.toggle_edit_mode(context)
            bpy.ops.bim.unassign_type(related_object=obj.name)
            tool.Blender.toggle_edit_mode(context)

        bpy.ops.mesh.separate(type=self.type)
        bpy.ops.object.mode_set(mode="OBJECT", toggle=False)
        new_objs = [obj]
        for new_obj in context.selected_objects:
            if new_obj == obj:
                continue
            # This is not very efficient, it needlessly copies the representations first.
            bonsai.core.root.copy_class(tool.Ifc, tool.Collector, tool.Geometry, tool.Root, obj=new_obj)
            new_objs.append(new_obj)
        for new_obj in new_objs:
            bpy.ops.bim.update_representation(obj=new_obj.name)


class OverrideOriginSet(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.override_origin_set"
    blender_op = bpy.ops.object.origin_set.get_rna_type()  # ty: ignore[missing-argument]
    bl_label = "IFC Origin Set"
    bl_description = (
        blender_op.description + ".\nAlso makes sure changes are in sync with IFC (operator works only on IFC objects)"
    )
    bl_options = {"REGISTER", "UNDO"}
    obj: bpy.props.StringProperty()
    blender_type_prop = blender_op.properties["type"]
    origin_type: bpy.props.EnumProperty(
        name=blender_type_prop.name,
        default=blender_type_prop.default,
        items=[(i.identifier, i.name, i.description) for i in blender_type_prop.enum_items],
    )

    def _execute(self, context):
        objs = [bpy.data.objects.get(self.obj)] if self.obj else context.selected_objects
        for obj in objs:
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            if tool.Ifc.is_moved(obj):
                core.edit_object_placement(tool.Ifc, tool.Geometry, tool.Surveyor, obj=obj)
            representation = tool.Geometry.get_active_representation(obj)
            if not representation:
                continue
            representation = ifcopenshell.util.representation.resolve_representation(representation)
            if not tool.Geometry.is_meshlike(representation):
                continue
            bpy.ops.object.origin_set(type=self.origin_type)
            bpy.ops.bim.update_representation(obj=obj.name)


class AddRepresentation(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.add_representation"
    bl_label = "Add Representation"
    bl_options = {"REGISTER", "UNDO"}
    representation_conversion_method: bpy.props.EnumProperty(
        items=[
            ("OUTLINE", "Trace Outline", "Traces outline by local XY axes, for Profile - by local XZ axes."),
            (
                "BOX",
                "Bounding Box",
                "Creates a bounding box representation.\n"
                "For Plan context - 2D bounding box by local XY axes,\n"
                "for Profile - 2D bounding box by local XZ axes.\n"
                "For other contexts - bounding box is 3d.",
            ),
            (
                "OBJECT",
                "From Object",
                (
                    "Copies geometry from another object.\n"
                    "Final version of the geometry will be used (e.g. with all modifiers, shape keys applied)"
                ),
            ),
            ("PROJECT", "Full Representation", "Reuses the current representation"),
            (
                "CUBE",
                "Cube",
                (
                    "Add cube representation.\n"
                    "Useful for adding a representation to an object without any representations"
                ),
            ),
        ],
        name="Representation Conversion Method",
    )

    def _execute(self, context):
        obj = context.active_object
        assert obj
        props = tool.Geometry.get_geometry_props()
        oprops = tool.Geometry.get_object_geometry_props(obj)
        ifc_context = int(oprops.contexts or "0") or None
        if not ifc_context:
            return
        ifc_context = tool.Ifc.get().by_id(ifc_context)

        original_data = obj.data

        conversion_method = self.representation_conversion_method
        if not original_data and conversion_method not in ("OBJECT", "CUBE"):
            self.report(
                {"ERROR"},
                (f"No mesh data found for the active object. Mesh data required for '{conversion_method}' method."),
            )
            return {"FINISH"}

        new_rep_data: bpy.types.Mesh | None = None
        if conversion_method == "OUTLINE":
            if ifc_context.ContextType == "Plan":
                new_rep_data = tool.Geometry.generate_outline_mesh(obj, axis="+Z")
            elif ifc_context.ContextIdentifier == "Profile":
                new_rep_data = tool.Geometry.generate_outline_mesh(obj, axis="-Y")
            else:
                new_rep_data = tool.Geometry.generate_outline_mesh(obj, axis="+Z")
            tool.Geometry.change_object_data(obj, new_rep_data, is_global=True)
        elif conversion_method == "BOX":
            if ifc_context.ContextType == "Plan":
                new_rep_data = tool.Geometry.generate_2d_box_mesh(obj, axis="Z")
            elif ifc_context.ContextIdentifier == "Profile":
                new_rep_data = tool.Geometry.generate_2d_box_mesh(obj, axis="Y")
            else:
                new_rep_data = tool.Geometry.generate_3d_box_mesh(obj)
            tool.Geometry.change_object_data(obj, new_rep_data, is_global=True)
        elif conversion_method in ("OBJECT", "CUBE"):
            if conversion_method == "OBJECT":
                if not (source_obj := props.representation_from_object):
                    self.report({"ERROR"}, "No object is selected to copy a representation from.")
                    return {"FINISHED"}

                depsgraph = context.evaluated_depsgraph_get()
                eval_obj = source_obj.evaluated_get(depsgraph)
                new_rep_data = bpy.data.meshes.new_from_object(eval_obj)
            else:  # CUBE
                new_rep_data = bpy.data.meshes.new("Cube")
                bm = tool.Blender.get_bmesh_for_mesh(new_rep_data)
                bmesh.ops.create_cube(bm, size=1)
                tool.Blender.apply_bmesh(new_rep_data, bm)

            if original_data:
                tool.Geometry.change_object_data(obj, new_rep_data, is_global=True)
            else:
                obj = tool.Geometry.recreate_object_with_data(obj, new_rep_data, is_global=True)

        try:
            core.add_representation(
                tool.Ifc,
                tool.Geometry,
                tool.Style,
                tool.Surveyor,
                obj=obj,
                context=ifc_context,
                ifc_representation_class=None,
                profile_set_usage=None,
            )
            # Object might be recreated, need to set it as active again.
            if context.active_object != obj:
                tool.Blender.set_active_object(obj)
            if new_rep_data:
                bpy.data.meshes.remove(new_rep_data)
        except core.IncompatibleRepresentationError:
            if obj.data != original_data:
                tool.Geometry.change_object_data(obj, original_data, is_global=True)
                if new_rep_data:
                    bpy.data.meshes.remove(new_rep_data)
            self.report({"ERROR"}, "No compatible representation for the context could be created.")
            return {"CANCELLED"}

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        props = tool.Geometry.get_geometry_props()
        row = self.layout.row()
        row.prop(self, "representation_conversion_method", text="")
        if self.representation_conversion_method == "OBJECT":
            row = self.layout.row()
            row.prop(props, "representation_from_object", text="")


class SelectConnection(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.select_connection"
    bl_label = "Select Connection"
    bl_options = {"REGISTER", "UNDO"}
    connection: bpy.props.IntProperty()

    def _execute(self, context):
        core.select_connection(tool.Geometry, connection=tool.Ifc.get().by_id(self.connection))


class SelectByRepresentationType(bpy.types.Operator):
    bl_idname = "bim.select_by_representation_type"
    bl_label = "Select By Representation Type"
    bl_description = (
        "Select objects whose active representation matches this type. "
        "Ctrl+Click to also include objects that have this type in any representation (active or not)"
    )
    bl_options = {"REGISTER", "UNDO"}
    representation_type: bpy.props.StringProperty()
    select_inactive: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.select_inactive = event.ctrl
        return self.execute(context)

    def execute(self, context):
        ifc = tool.Ifc.get()
        if not ifc:
            return {"CANCELLED"}
        # Strip the "*" suffix used for mapped/resolved representations.
        target_type = self.representation_type.rstrip("*")
        matched = 0
        for obj in context.visible_objects:
            element = tool.Ifc.get_entity(obj)
            if not element:
                obj.select_set(False)
                continue
            if self.select_inactive:
                # Ctrl: match any representation on the element, active or not.
                has_type = any(
                    (ifcopenshell.util.representation.resolve_representation(rep).RepresentationType or "") == target_type
                    for rep in ifcopenshell.util.representation.get_representations_iter(element)
                )
            else:
                # Default: match only the currently active (displayed) representation.
                active_rep = tool.Geometry.get_active_representation(obj)
                if active_rep is None:
                    obj.select_set(False)
                    continue
                resolved = ifcopenshell.util.representation.resolve_representation(active_rep)
                has_type = (resolved.RepresentationType or "") == target_type
            obj.select_set(has_type)
            if has_type:
                matched += 1
        mode = "any representation" if self.select_inactive else "active representation"
        self.report({"INFO"}, f"Selected {matched} object(s) with RepresentationType '{target_type}' ({mode})")
        return {"FINISHED"}


class RemoveConnection(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.remove_connection"
    bl_label = "Remove Connection"
    bl_options = {"REGISTER", "UNDO"}
    connection: bpy.props.IntProperty()

    def _execute(self, context):
        core.remove_connection(tool.Geometry, connection=tool.Ifc.get().by_id(self.connection))


class SwitchRepresentation(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.switch_representation"
    bl_label = "Switch Representation"
    bl_options = {"REGISTER", "UNDO"}
    obj: bpy.props.StringProperty()
    ifc_definition_id: bpy.props.IntProperty()
    disable_opening_subtractions: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        if (obj := context.active_object) and obj.mode == "OBJECT":
            return True
        cls.poll_message_set("Only available in OBJECT mode - Press TAB in the viewport")
        return False

    def _execute(self, context):
        provided_representation = tool.Ifc.get().by_id(self.ifc_definition_id)
        ifc_context = provided_representation.ContextOfItems
        for obj in tool.Blender.get_selected_objects():
            if not (element := tool.Ifc.get_entity(obj)) or obj.mode != "OBJECT":
                continue

            # Find representation to switch to.
            if (active_representation := tool.Geometry.get_active_representation(obj)) is None:
                # No active representation => probably has no representations.
                continue
            elif obj == context.active_object:
                # Prioritize provided representation.
                representation = provided_representation
            elif active_representation.ContextOfItems == ifc_context:
                # Prioritize already active representation if context matches.
                representation = active_representation
            else:
                representation = ifcopenshell.util.representation.get_representation(element, ifc_context)
                if not representation:
                    continue

            core.switch_representation(
                tool.Ifc,
                tool.Geometry,
                obj=obj,
                representation=representation,
            )


class RemoveRepresentation(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.remove_representation"
    bl_label = "Remove Representation"
    bl_options = {"REGISTER", "UNDO"}
    representation_id: bpy.props.IntProperty()

    if TYPE_CHECKING:
        representation_id: int

    def _execute(self, context):
        start_time = time()
        assert context.active_object
        core.remove_representation(
            tool.Ifc,
            tool.Geometry,
            obj=context.active_object,
            representation=tool.Ifc.get().by_id(self.representation_id),
        )
        operator_time = time() - start_time
        if operator_time > 10:
            self.report({"INFO"}, f"{self.bl_label} was finished in {operator_time:.2f} seconds.")


class PurgeUnusedRepresentations(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.purge_unused_representations"
    bl_label = "Purge Unused Representations"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        purged_representations = core.purge_unused_representations(tool.Ifc, tool.Geometry)
        self.report({"INFO"}, f"{purged_representations} representations were purged.")


class UpdateRepresentation(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.update_representation"
    bl_label = "Update Representation"
    bl_description = (
        "Write selected objects representations to IFC.\n"
        "Converting to tesellation will also unassign material layer/profile sets.\n"
        "A star in the operator name indicates that active object representation in IFC is not yet synced with Blender.\n"
        "ALT+CLICK to apply openings to the mesh"
    )
    bl_options = {"REGISTER", "UNDO"}
    obj: bpy.props.StringProperty()
    ifc_representation_class: bpy.props.StringProperty()
    apply_openings: bpy.props.BoolProperty(
        name="Apply Openings",
        description=(
            "Whether to apply openings to the mesh.\n"
            "If False, operator will skip updating representation that has openings"
        ),
        default=False,
        options={"SKIP_SAVE"},
    )

    from_ui = False

    def invoke(self, context, event):
        if event.type == "LEFTMOUSE" and event.alt:
            self.apply_openings = True

        self.from_ui = True
        return self.execute(context)

    def _execute(self, context):
        if context.view_layer.objects.active and context.view_layer.objects.active.mode != "OBJECT":
            # Ensure mode is object to prevent invalid mesh data causing CTD
            bpy.ops.object.mode_set(mode="OBJECT", toggle=False)

        obj_name: str = self.obj
        objs = [bpy.data.objects[obj_name]] if obj_name else context.selected_objects
        self.file = tool.Ifc.get()

        # Tessellated face sets (IfcTriangulatedFaceSet/IfcPolygonalFaceSet) were
        # introduced in IFC4 and do not exist in IFC2X3. Catch this early so we
        # don't silently fall back to a faceted brep after stripping materials.
        if self.ifc_representation_class == "IfcTessellatedFaceSet" and self.file.schema == "IFC2X3":
            self.report({"ERROR"}, "Tessellated face sets are not supported in IFC2X3.")
            return {"CANCELLED"}

        for obj in objs:
            # TODO: write unit tests to see how this bulk operation handles
            # contradictory ifc_representation_class values and when
            # ifc_representation_class is IfcTextLiteral
            data = obj.data
            if not tool.Geometry.is_data_supported_for_adding_representation(data):
                continue
            self.update_obj_mesh_representation(context, obj)
            tool.Ifc.finish_edit(obj)
        tool.Geometry.reload_representation(objs)
        return {"FINISHED"}

    def update_obj_mesh_representation(self, context: bpy.types.Context, obj: bpy.types.Object) -> None:
        data = obj.data
        assert tool.Geometry.is_data_supported_for_adding_representation(data)
        mprops = tool.Geometry.get_mesh_props(data)

        product = tool.Ifc.get_entity(obj)
        assert product
        material = ifcopenshell.util.element.get_material(product, should_skip_usage=True)

        # NOTE: Currently iterator doesn't detect whether opening is actually affected the representation
        # or it's just present on the element. In theory, we can also allow editing representations
        # if we know that representation wasn't affected by existing openings.
        has_openings = tool.Geometry.has_openings(product) and tool.Geometry.get_mesh_props(data).has_openings_applied
        if has_openings and not self.apply_openings:
            # Meshlike things with openings can only be updated without openings applied.
            if self.from_ui:
                self.report(
                    {"ERROR"},
                    f"Object '{obj.name}' has openings. "
                    "ALT+click the button to bake the openings into the new representation.",
                )
            return

        if product.is_a("IfcGridAxis"):
            # Grid geometry does not follow the "representation" paradigm and needs to be treated specially
            tool.Model.create_axis_curve(obj, product)
            return
        elif product.is_a("IfcRelSpaceBoundary"):
            # TODO refactor
            settings = tool.Boundary.get_assign_connection_geometry_settings(obj)
            ifcopenshell.api.boundary.assign_connection_geometry(tool.Ifc.get(), **settings)
            return

        if tool.Ifc.is_moved(obj) or tool.Geometry.is_scaled(obj):
            core.edit_object_placement(tool.Ifc, tool.Geometry, tool.Surveyor, obj=obj)

        old_representation = tool.Geometry.get_active_representation(obj)
        assert old_representation
        if material and material.is_a() in ["IfcMaterialProfileSet", "IfcMaterialLayerSet"]:
            if self.ifc_representation_class == "IfcTessellatedFaceSet":
                # We are explicitly casting to a tessellation, so remove all parametric materials.
                element_type = ifcopenshell.util.element.get_type(product)
                if element_type:  # Some invalid IFCs use material sets without a type.
                    ifcopenshell.api.material.unassign_material(self.file, products=[element_type])
                    tool.Material.ensure_material_unassigned([element_type])
                ifcopenshell.api.material.unassign_material(self.file, products=[product])
                tool.Material.ensure_material_unassigned([product])

                # Required after ensure_material_unassigned, since data might be recreated.
                data = obj.data
                assert tool.Geometry.is_data_supported_for_adding_representation(data)
                mprops = tool.Geometry.get_mesh_props(data)
            else:
                # These objects are parametrically based on an axis and should not be modified as a mesh
                if extrusion := tool.Model.get_extrusion(old_representation):
                    self.report(
                        {"INFO"},
                        f"Representation for '{obj.name}' wasn't updated because "
                        "it has material set and extrusion that probably was defined parametrically.",
                    )
                    return

        context_of_items = old_representation.ContextOfItems

        # TODO: remove this code a bit later
        # added this as a fallback for easier transition some annotation types to 3d
        # if they were create before as 2d
        element = tool.Ifc.get_entity(obj)
        assert element
        if tool.Drawing.is_annotation_object_type(element, ("FALL", "SECTION_LEVEL", "PLAN_LEVEL")):
            context_of_items = tool.Drawing.get_annotation_context("MODEL_VIEW")

        representation_data = {
            "context": context_of_items,
            "blender_object": obj,
            "geometry": obj.data,
            "coordinate_offset": tool.Geometry.get_cartesian_point_offset(obj),
            "total_items": max(1, len(obj.material_slots)),
            "should_force_faceted_brep": tool.Geometry.should_force_faceted_brep(),
            "should_force_triangulation": tool.Geometry.should_force_triangulation(),
            "should_generate_uvs": tool.Geometry.should_generate_uvs(obj),
            "ifc_representation_class": self.ifc_representation_class,
        }

        if not self.ifc_representation_class:
            representation_data["ifc_representation_class"] = tool.Geometry.get_ifc_representation_class(
                product, old_representation
            )
            representation_data["profile_set_usage"] = tool.Geometry.get_profile_set_usage(product)
            representation_data["text_literal"] = tool.Geometry.get_text_literal(old_representation)

        if tool.Geometry.is_structural_face_mesh(obj, context_of_items):
            new_representation = tool.Geometry.add_structural_face_representation(obj, context_of_items)
        else:
            # TODO: replace with core.add_representation?
            new_representation = ifcopenshell.api.geometry.add_representation(self.file, **representation_data)
        if new_representation is None:
            self.report({"ERROR"}, "Error creating representation for Blender object.")
            return {"CANCELLED"}

        if tool.Geometry.is_body_representation(new_representation):
            [
                tool.Geometry.run_style_add_style(obj=mat)
                for mat in tool.Geometry.get_object_materials_without_styles(obj)
            ]
        props = tool.Geometry.get_geometry_props()
        ifcopenshell.api.style.assign_representation_styles(
            self.file,
            shape_representation=new_representation,
            styles=tool.Geometry.get_styles(obj, only_assigned_to_faces=True),
            should_use_presentation_style_assignment=props.should_use_presentation_style_assignment,
        )
        tool.Geometry.record_object_materials(obj)

        # TODO: move this into a replace_representation usecase or something
        for inverse in self.file.get_inverse(old_representation):
            ifcopenshell.util.element.replace_attribute(inverse, old_representation, new_representation)

        # As openings are already 'baked' to the geometry, we mark their representation as 'Reference'
        # as they're not part of the object representation anymore.
        if has_openings and self.apply_openings:
            ifc_context = new_representation.ContextOfItems
            for opening_rel in tool.Geometry.get_openings(product):
                opening = opening_rel.RelatedOpeningElement
                representation = ifcopenshell.util.representation.get_representation(opening, ifc_context)
                if not representation:
                    continue
                representation.RepresentationIdentifier = "Reference"

        tool.Ifc.link(new_representation, data)
        data.name = tool.Loader.get_mesh_name(new_representation)

        # TODO: In simple scenarios, a type has a ShapeRepresentation of ID
        # 123. This is then mapped through mapped representations by
        # occurrences, with no cartesian transformation. In this case, the mesh
        # data is 100% shared and therefore all have the same mesh name
        # referencing ID 123. (i.e. the local origins are shared). However, in
        # complex scenarios, occurrences may have their own cartesian
        # transformation (via MappingTarget). This will mean that occurrences
        # will not share the same mesh data and will instead reference a
        # different ShapeRepresentation ID. In this scenario, we have to
        # propagate the obj.data back to the type itself and all sibling
        # occurrences and accommodate their individual cartesian
        # transformations.

        core.remove_representation(tool.Ifc, tool.Geometry, obj=obj, representation=old_representation)
        if mprops.ifc_parameters:
            core.get_representation_ifc_parameters(tool.Geometry, obj=obj)

        # Persist an edited opening void onto its filling type's 'Reference' template so the
        # change survives type duplication/append/switching and propagates to siblings. This
        # catches the edited_objs commit path; the in-place item edit is caught in
        # bim.override_mode_set_object.
        edited_element = tool.Ifc.get_entity(obj)
        if edited_element and edited_element.is_a("IfcOpeningElement"):
            from bonsai.bim.module.model.opening import FilledOpeningGenerator

            FilledOpeningGenerator().update_type_template_from_opening(edited_element)


class UpdateParametricRepresentation(bpy.types.Operator):
    bl_idname = "bim.update_parametric_representation"
    bl_label = "Update Parametric Representation"
    bl_options = {"REGISTER", "UNDO"}
    index: bpy.props.IntProperty()

    @classmethod
    def poll(cls, context):
        return (obj := context.active_object) and obj.mode == "OBJECT" and tool.Geometry.has_mesh_properties(obj.data)

    def execute(self, context):
        self.file = tool.Ifc.get()
        obj = context.active_object
        assert obj and tool.Geometry.has_mesh_properties(obj.data)
        props = tool.Geometry.get_mesh_props(obj.data)
        parameter = props.ifc_parameters[self.index]
        self.file.by_id(parameter.step_id)[parameter.index] = parameter.value
        show_representation_parameters = bool(props.ifc_parameters)
        core.switch_representation(
            tool.Ifc,
            tool.Geometry,
            obj=obj,
            representation=tool.Ifc.get().by_id(props.ifc_definition_id),
        )
        if show_representation_parameters:
            core.get_representation_ifc_parameters(tool.Geometry, obj=obj)
        return {"FINISHED"}


class GetRepresentationIfcParameters(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.get_representation_ifc_parameters"
    bl_label = "Get Representation IFC Parameters"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = context.active_object
        assert obj and tool.Geometry.has_mesh_properties(data := obj.data)
        core.get_representation_ifc_parameters(tool.Geometry, obj=obj)
        parameters = tool.Geometry.get_mesh_props(data).ifc_parameters
        self.report({"INFO"}, f"{len(parameters)} parameters found.")


class CopyRepresentation(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.copy_representation"
    bl_label = "Copy Representation"
    bl_options = {"REGISTER", "UNDO"}
    obj: bpy.props.StringProperty()

    def _execute(self, context):
        if not context.active_object:
            return
        bm = bmesh.new()
        bm.from_mesh(context.active_object.data)
        geometric_context = tool.Root.get_representation_context(
            tool.Root.get_object_representation(context.active_object)
        )
        for obj in context.selected_objects:
            if obj == context.active_object:
                continue
            if obj.data:
                element = tool.Ifc.get_entity(obj)
                if not element:
                    continue
                bm.to_mesh(obj.data)
                old_rep = tool.Geometry.get_representation_by_context(element, geometric_context)
                if old_rep:
                    ifcopenshell.api.geometry.unassign_representation(
                        tool.Ifc.get(), product=element, representation=old_rep
                    )
                    ifcopenshell.api.geometry.remove_representation(tool.Ifc.get(), representation=old_rep)
                core.add_representation(
                    tool.Ifc,
                    tool.Geometry,
                    tool.Style,
                    tool.Surveyor,
                    obj=obj,
                    context=geometric_context,
                    ifc_representation_class=None,
                    profile_set_usage=None,
                )


def lock_error_message(name: str) -> str:
    return f"'{name}' is locked. Unlock it via the Spatial panel in the Project Overview tab."


def calc_delete_is_batch(ifc_file: ifcopenshell.file, context: bpy.types.Context) -> bool:
    total_elements = len(tool.Ifc.get().entity_names())
    total_polygons = sum([len(o.data.polygons) for o in context.selected_objects if o.type == "MESH"])
    # These numbers are a bit arbitrary, but basically batching is only
    # really necessary on large models and large geometry removals.
    is_batch = total_elements > 500000 and total_polygons > 2000
    return is_batch


class OverrideDelete(bpy.types.Operator):
    bl_idname = "bim.override_object_delete"
    bl_label = "IFC Delete"
    blender_op = bpy.ops.object.delete.get_rna_type()  # ty: ignore[missing-argument]
    bl_description = (
        blender_op.description
        + ".\nAlso makes sure changes in sync with IFC."
        + "\n\nIn IFC projects should be used always instead of 'object.delete'"
        + " to avoid producing invalid IFC objects."
    )
    bl_options = {"REGISTER", "UNDO"}

    # IFC Delete is always global as we assume just 1 scene in IFC project.
    # The prop is only needed to support default Blender behaviour when IFC project is not loaded.
    use_global: bpy.props.BoolProperty(default=False)

    confirm: bpy.props.BoolProperty(default=True)
    is_batch: bpy.props.BoolProperty(name="Is Batch", default=False)

    @classmethod
    def poll(cls, context):
        # Match `object.delete` poll for consistency.
        # `object.delete` poll just checks for OBJECT mode.
        poll = bpy.ops.object.delete.poll()  # ty: ignore[missing-argument]
        if poll:
            return True
        cls.poll_message_set("Only available in OBJECT mode")
        return False

    def execute(self, context):
        if not context.selected_objects:
            return {"FINISHED"}
        # Deep magick from the dawn of time
        if tool.Ifc.get() is None:
            bpy.ops.object.delete(use_global=self.use_global, confirm=self.confirm)
            # TODO: is this still needed?
            # Required otherwise gizmos are still visible
            context.view_layer.objects.active = None
            return {"FINISHED"}
        else:
            return IfcStore.execute_ifc_operator(self, context)

    def invoke(self, context, event):
        if not context.selected_objects:
            return {"FINISHED"}
        assert context.window_manager
        ifc_file = tool.Ifc.get()
        if ifc_file is None:
            return bpy.ops.object.delete("INVOKE_DEFAULT", use_global=self.use_global, confirm=self.confirm)
        else:
            self.is_batch = calc_delete_is_batch(ifc_file, context)
            if self.is_batch:
                return context.window_manager.invoke_props_dialog(self)
            elif self.confirm:
                return context.window_manager.invoke_confirm(self, event)
        self.confirm = True
        return self.execute(context)

    def draw(self, context):
        assert self.layout
        row = self.layout.row()
        row.prop(self, "is_batch", text="Enable Faster Deletion")
        if self.is_batch:
            row = self.layout.row()
            row.label(text="Warning: Faster deletion will use more memory.", icon="ERROR")
        row = self.layout.row()
        row.label(text="See system console for deletion progress.")

    def _execute(self, context: bpy.types.Context):
        start_time = time()

        if self.is_batch:
            ifcopenshell.util.element.batch_remove_deep2(tool.Ifc.get())

        # Very important to create a copy of selected objects before objects might get deleted.
        # Acessing it after might produce a crash in Blender <4.4 and `None` values in >=4.4.
        # See https://projects.blender.org/blender/blender/issues/138325
        objects_to_remove = context.selected_objects

        self.process_arrays(context)

        # Track aggregates before deleting their parts
        aggregates_to_check = self.track_aggregates(objects_to_remove)

        # Snapshot the set of IFC entity ids being deleted in this batch so the
        # connection-rel cascade inside `delete_ifc_object` can suppress
        # partner-side regenerate when the partner is also about to vanish.
        batch_being_deleted_ids: set[int] = set()
        for obj in objects_to_remove:
            if not tool.Blender.is_valid_data_block(obj):
                continue
            if (entity := tool.Ifc.get_entity(obj)) is not None:
                batch_being_deleted_ids.add(entity.id())

        clear_active_object = True

        for i, obj in enumerate(objects_to_remove, 1):
            # Log time.
            time_since_start = time() - start_time
            is_valid_data_block = tool.Blender.is_valid_data_block(obj)
            if time_since_start > 10:
                obj_name = f" ({obj.name})" if is_valid_data_block else ""
                print(
                    f"Removing object {i}/{len(objects_to_remove)}{obj_name}. "
                    f"Time since start: {time_since_start:.2f} seconds."
                )

            if not is_valid_data_block:
                continue

            element = tool.Ifc.get_entity(obj)
            if element:
                if tool.Geometry.is_locked(element):
                    if obj == context.view_layer.objects.active:
                        clear_active_object = False
                    self.report({"ERROR"}, lock_error_message(obj.name))
                    continue
                if ifcopenshell.util.element.get_pset(element, "BBIM_Array"):
                    self.report({"INFO"}, "Elements that are part of an array cannot be deleted.")
                    continue
                if element.is_a("IfcDocumentReference"):
                    self.report({"INFO"}, "Linked models cannot be deleted.")
                    continue
                if element.is_a("IfcGridAxis"):
                    # Deleting the last W axis is OK
                    if ((grid := element.PartOfU) and len(grid[0].UAxes) == 1) or (
                        (grid := element.PartOfV) and len(grid[0].VAxes) == 1
                    ):
                        self.report(
                            {"INFO"}, "The last grid axis of a grid cannot be deleted. Delete the grid instead."
                        )
                        continue
                if tool.Drawing.is_auto_annotation(element):
                    self.report({"INFO"}, "References cannot be deleted. Exclude the referenced element instead.")
                    continue
                tool.Geometry.delete_ifc_object(obj, batch_being_deleted_ids=batch_being_deleted_ids)
            elif tool.Geometry.is_representation_item(obj):
                tool.Geometry.delete_ifc_item(obj)
            else:
                bpy.data.objects.remove(obj)

        # Delete empty aggregates after deleting their parts
        self.delete_empty_aggregates(aggregates_to_check)

        for opening in tool.Model.get_model_props().openings:
            if opening.obj is not None and not tool.Ifc.get_entity(opening.obj):
                bpy.data.objects.remove(opening.obj)
        tool.Model.purge_scene_openings()

        if self.is_batch:
            old_file = tool.Ifc.get()
            old_file.end_transaction()
            new_file = ifcopenshell.util.element.unbatch_remove_deep2(tool.Ifc.get())
            new_file.begin_transaction()
            tool.Ifc.set(new_file)
            self.transaction_data = {"old_file": old_file, "new_file": new_file}
            IfcStore.add_transaction_operation(self)

        if clear_active_object:
            # Required otherwise gizmos are still visible
            context.view_layer.objects.active = None

        operator_time = time() - start_time
        if operator_time > 10:
            self.report({"INFO"}, "IFC Delete was finished in {:.2f} seconds".format(operator_time))

        return {"FINISHED"}

    def rollback(self, data):
        tool.Ifc.set(data["old_file"])
        data["old_file"].undo()

    def commit(self, data):
        data["old_file"].redo()
        tool.Ifc.set(data["new_file"])

    def track_aggregates(self, objects_to_remove):
        """Track aggregates that contain objects being deleted"""
        aggregates_to_check = set()
        for obj in objects_to_remove:
            if not tool.Blender.is_valid_data_block(obj):
                continue
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            aggregate = ifcopenshell.util.element.get_aggregate(element)
            if aggregate:
                aggregates_to_check.add(aggregate)
        return aggregates_to_check

    def delete_empty_aggregates(self, aggregates_to_check):
        """Delete aggregates that now have no parts"""
        deleted_aggregates = []
        for aggregate in aggregates_to_check:
            # Check if aggregate still exists (might have been deleted already)
            try:
                aggregate.id()
            except:
                continue

            # Skip spatial elements - they should not be deleted even if empty
            if aggregate.is_a("IfcSpatialElement"):
                continue

            related_objects = ifcopenshell.util.element.get_parts(aggregate)
            if len(related_objects) == 0:
                aggregate_name = aggregate.Name or f"{aggregate.is_a()} #{aggregate.id()}"
                deleted_aggregates.append(aggregate_name)

                aggregate_obj = tool.Ifc.get_object(aggregate)
                if aggregate_obj and tool.Blender.is_valid_data_block(aggregate_obj):
                    tool.Geometry.delete_ifc_object(aggregate_obj)

        # Show info message if aggregates were deleted
        if deleted_aggregates:
            if len(deleted_aggregates) == 1:
                self.report(
                    {"INFO"}, f"Aggregate '{deleted_aggregates[0]}' was deleted because it had no remaining parts"
                )
            else:
                aggregate_list = ", ".join(f"'{name}'" for name in deleted_aggregates)
                self.report({"INFO"}, f"Aggregates {aggregate_list} were deleted because they had no remaining parts")

    def process_arrays(self, context: bpy.types.Context) -> None:
        ifc_file = tool.Ifc.get()
        selected_objects = set(context.selected_objects)
        array_parents: set[ifcopenshell.entity_instance] = set()
        for obj in context.selected_objects:
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            pset = ifcopenshell.util.element.get_pset(element, "BBIM_Array")
            if not pset:
                continue
            try:
                array_parents.add(ifc_file.by_guid(pset["Parent"]))
            except RuntimeError:
                continue

        for array_parent in array_parents:
            array_parent_obj = tool.Ifc.get_object(array_parent)
            data = [(i, data) for i, data in enumerate(tool.Array.get_modifiers_data(array_parent))]
            # NOTE: there is a way to remove arrays more precisely but it's more complex
            for i, modifier_data in reversed(data):
                children = set(tool.Array.get_children_objects(modifier_data))
                if children.issubset(selected_objects):
                    with context.temp_override(active_object=array_parent_obj):
                        bpy.ops.bim.remove_array(item=i)
                else:
                    break  # allows to remove only n last layers of an array


class SelectedIdsData(NamedTuple):
    objects: set[bpy.types.Object]
    collections: set[bpy.types.Collection]


class OverrideOutlinerDelete(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.override_outliner_delete"
    bl_label = "IFC Delete"
    blender_op = bpy.ops.outliner.delete.get_rna_type()  # ty: ignore[missing-argument]
    bl_description = (
        blender_op.description
        + ".\nAlso makes sure changes in sync with IFC."
        + "\n\nIn IFC projects should be used always instead of 'outliner.delete'"
        + " to avoid producing invalid IFC objects."
    )
    bl_options = {"REGISTER", "UNDO"}
    hierarchy: bpy.props.BoolProperty(default=False)
    is_batch: bpy.props.BoolProperty(name="Is Batch", default=False)

    @classmethod
    def poll(cls, context) -> bool:
        # Match `outliner.delete` poll for consistency.
        # `outliner.delete` just checks `area.type` == `OUTLINER`.
        poll = bpy.ops.outliner.delete.poll()  # ty: ignore[missing-argument]
        if poll:
            return True
        cls.poll_message_set("Only available from Outliner.")
        return False

    def execute(self, context):  # ty:ignore[override-of-final-method]
        if len(getattr(context, "selected_ids", [])) == 0:
            return {"FINISHED"}

        # In this override, we don't check self.hierarchy. This effectively
        # makes Delete and Delete Hierarchy identical. This is on purpose, since
        # non-hierarchical deletion may imply a whole bunch of potentially
        # unintended IFC spatial modifications. To make life less confusing for
        # the user, Delete means Delete. End of story.
        # Deep magick from the dawn of time
        if tool.Ifc.get():
            return IfcStore.execute_ifc_operator(self, context)
        # https://blender.stackexchange.com/questions/203729/python-get-selected-objects-in-outliner
        # TODO: replace with outliner.delete?
        selected_ids_data = self.get_selected_ids_data(context)
        for obj in selected_ids_data.objects:
            bpy.data.objects.remove(obj)
        for collection in selected_ids_data.collections:
            bpy.data.collections.remove(collection)
        return {"FINISHED"}

    def invoke(self, context, event):
        if len(getattr(context, "selected_ids", [])) == 0:
            return {"FINISHED"}

        assert context.window_manager
        ifc_file = tool.Ifc.get()
        if ifc_file:
            self.is_batch = calc_delete_is_batch(ifc_file, context)
            if self.is_batch:
                return context.window_manager.invoke_props_dialog(self)
        return self.execute(context)

    def draw(self, context):
        row = self.layout.row()
        row.prop(self, "is_batch", text="Enable Faster Deletion")
        if self.is_batch:
            row = self.layout.row()
            row.label(text="Warning: Faster deletion will use more memory.", icon="ERROR")

    def _execute(self, context):
        selected_ids_data = self.get_selected_ids_data(context)

        if selected_ids_data.objects:
            try:
                with context.temp_override(selected_objects=list(selected_ids_data.objects)):
                    bpy.ops.bim.override_object_delete(is_batch=self.is_batch)
            except RuntimeError as e:
                error_reports = tool.Blender.extract_error_reports(e)
                if not error_reports:
                    raise
                tool.Blender.report_operator_errors(self, error_reports)

        for collection in selected_ids_data.collections:
            # Removing an aggregate object would also remove it's collection
            # making the collection data-block invalid.
            if not tool.Blender.is_valid_data_block(collection):
                continue
            if collection.all_objects:
                continue
            bpy.data.collections.remove(collection)
        return {"FINISHED"}

    @classmethod
    def get_selected_ids_data(cls, context: bpy.types.Context) -> SelectedIdsData:
        objects_to_delete: set[bpy.types.Object] = set()
        collections_to_delete: set[bpy.types.Collection] = set()
        for item in context.selected_ids:
            if isinstance(item, bpy.types.Collection):
                collection_data = cls.get_collection_objects_and_children(item)
                objects_to_delete |= collection_data["objects"]
                collections_to_delete |= collection_data["children"]
                collections_to_delete.add(item)
            elif isinstance(item, bpy.types.Object):
                objects_to_delete.add(item)
        return SelectedIdsData(objects_to_delete, collections_to_delete)

    @staticmethod
    def get_collection_objects_and_children(collection: bpy.types.Collection) -> dict[str, Any]:
        return {"objects": set(collection.all_objects), "children": set(collection.children_recursive)}


class OverrideDuplicateMoveMacro(bpy.types.Macro):
    bl_idname = "bim.override_object_duplicate_move_macro"
    bl_label = "IFC Duplicate Objects"
    bl_options = {"REGISTER", "UNDO"}


class OverrideDuplicateMove(bpy.types.Operator):
    bl_idname = "bim.override_object_duplicate_move"
    bl_label = "IFC Duplicate Objects"
    bl_options = {"REGISTER", "UNDO"}
    is_interactive: bpy.props.BoolProperty(name="Is Interactive", default=True)

    @classmethod
    def poll(cls, context) -> bool:
        # Match `object.duplicate_move` poll for consistency.
        # `object.duplicate_move` poll checks for OBJECT mode.
        poll = bpy.ops.object.duplicate_move.poll()  # ty: ignore[missing-argument]
        if poll:
            return True
        cls.poll_message_set("Only available in OBJECT mode")
        return False

    def execute(self, context):
        if not context.selected_objects:
            return {"FINISHED"}
        return OverrideDuplicateMove.execute_duplicate_operator(self, context, linked=False)

    def _execute(self, context):
        return OverrideDuplicateMove.execute_ifc_duplicate_operator(self, context)

    @staticmethod
    def execute_duplicate_operator(
        operator: bpy.types.Operator, context: bpy.types.Context, linked: bool = False
    ) -> set["rna_enums.OperatorReturnItems"]:
        # Deep magick from the dawn of time
        if tool.Ifc.get() and tool.Model.has_selected_ifc_objects(include_active=False):
            IfcStore.execute_ifc_operator(operator, context)
            return {"FINISHED"}

        if linked:
            bpy.ops.object.duplicate_move_linked()
        else:
            bpy.ops.object.duplicate_move()
        return {"FINISHED"}

    @staticmethod
    def execute_ifc_duplicate_operator(operator: bpy.types.Operator, context: bpy.types.Context, linked: bool = False):
        objects_to_remove: set[bpy.types.Object] = set()

        for obj in context.selected_objects:
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue

            if element.is_a("IfcAnnotation") and element.ObjectType == "DRAWING":
                objects_to_remove.add(obj)
                operator.report({"ERROR"}, f"Drawing '{obj.name}' not duplicated.")
                continue

            if element.is_a("IfcDocumentReference"):
                objects_to_remove.add(obj)
                operator.report({"ERROR"}, f"Linked model '{obj.name}' not duplicated.")
                continue

            if tool.Geometry.is_locked(element):
                objects_to_remove.add(obj)
                operator.report({"ERROR"}, lock_error_message(obj.name))

        for obj in objects_to_remove:
            tool.Blender.deselect_object(obj)

        # Expand selection to include all parts of selected aggregates
        objects_to_duplicate = set(context.selected_objects) - objects_to_remove
        expanded_objects = set(objects_to_duplicate)

        for obj in objects_to_duplicate:
            element = tool.Ifc.get_entity(obj)
            if element and element.is_a("IfcElementAssembly"):
                parts = tool.Aggregate.get_parts_recursively(element)
                for part in parts:
                    part_obj = tool.Ifc.get_object(part)
                    if part_obj:
                        expanded_objects.add(part_obj)

        # Store parent aggregate relationships
        parent_aggregates = {}

        for obj in expanded_objects:
            element = tool.Ifc.get_entity(obj)
            if element and element.is_a("IfcElementAssembly"):
                parent_aggregate = ifcopenshell.util.element.get_aggregate(element)
                if parent_aggregate:
                    parent_aggregates[element] = parent_aggregate

        old_to_new, new_active_obj = tool.Geometry.duplicate_ifc_objects(
            expanded_objects,
            linked=linked,
            active_object=context.active_object,
        )

        # Restore parent aggregate relationships, but only for parents that were NOT duplicated
        for old_elem, new_elems in old_to_new.items():
            if old_elem in parent_aggregates:
                old_parent = parent_aggregates[old_elem]

                # Check if the parent was also duplicated
                if old_parent in old_to_new:
                    # The duplication already created the correct nested relationship
                    continue

                # Parent was NOT duplicated, so we need to assign to the original parent
                for new_elem in new_elems:
                    new_obj = tool.Ifc.get_object(new_elem)
                    parent_obj = tool.Ifc.get_object(old_parent)
                    if new_obj and parent_obj:
                        bonsai.core.aggregate.assign_object(
                            tool.Ifc,
                            tool.Aggregate,
                            tool.Collector,
                            relating_obj=parent_obj,
                            related_obj=new_obj,
                        )

        # Select all duplicated objects and their parts
        all_objects_to_select = set()
        for old_elem, new_elems in old_to_new.items():
            for new_elem in new_elems:
                new_obj = tool.Ifc.get_object(new_elem)
                if new_obj:
                    all_objects_to_select.add(new_obj)

                    # If it's an aggregate, also select all its parts
                    if new_elem.is_a("IfcElementAssembly"):
                        parts = tool.Aggregate.get_parts_recursively(new_elem)
                        for part in parts:
                            part_obj = tool.Ifc.get_object(part)
                            if part_obj:
                                all_objects_to_select.add(part_obj)

        # Non-IFC duplicates aren't tracked in old_to_new but are left selected by duplicate_ifc_objects
        all_objects_to_select.update(obj for obj in context.selected_objects if not tool.Ifc.get_entity(obj))

        # Deselect everything first
        bpy.ops.object.select_all(action="DESELECT")

        # Select all the duplicated objects
        for obj in all_objects_to_select:
            obj.select_set(True)

        if new_active_obj:
            context.view_layer.objects.active = new_active_obj

        return old_to_new


class OverrideDuplicateMoveLinkedMacro(bpy.types.Macro):
    bl_idname = "bim.override_object_duplicate_move_linked_macro"
    bl_label = "IFC Duplicate Linked"
    bl_options = {"REGISTER", "UNDO"}


class OverrideDuplicateMoveLinked(bpy.types.Operator):
    bl_idname = "bim.override_object_duplicate_move_linked"
    bl_label = "IFC Duplicate Linked"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    def execute(self, context):
        return OverrideDuplicateMove.execute_duplicate_operator(self, context, linked=True)

    def _execute(self, context):
        return OverrideDuplicateMove.execute_ifc_duplicate_operator(self, context, linked=True)


class DuplicateMoveLinkedAggregateMacro(bpy.types.Macro):
    bl_description = "Create and move a new linked aggregate"
    bl_idname = "bim.object_duplicate_move_linked_aggregate_macro"
    bl_label = "IFC Duplicate and Move Linked Aggregate"
    bl_options = {"REGISTER", "UNDO"}


OldToNewType = dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]]


class DuplicateMoveLinkedAggregate(bpy.types.Operator):
    bl_idname = "bim.object_duplicate_move_linked_aggregate"
    bl_label = "IFC Duplicate and Move Linked Aggregate"
    bl_options = {"REGISTER", "UNDO"}
    is_interactive: bpy.props.BoolProperty(name="Is Interactive", default=True)

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    def execute(self, context):
        return OverrideDuplicateMove.execute_duplicate_operator(self, context, linked=False)

    def _execute(self, context):
        return DuplicateMoveLinkedAggregate.execute_ifc_duplicate_linked_aggregate_operator(self, context)

    @staticmethod
    def execute_ifc_duplicate_linked_aggregate_operator(self, context, location_from_3d_cursor=False):
        ifc_file = tool.Ifc.get()
        self.new_active_obj = None
        self.group_name = "BBIM_Linked_Aggregate"
        self.pset_name = "BBIM_Linked_Aggregate"
        all_old_to_new = {}  # Track all duplicates created

        def select_objects_and_add_data(element: ifcopenshell.entity_instance) -> None:
            add_linked_aggregate_group(element)
            obj = tool.Ifc.get_object(element)
            obj.select_set(True)
            parts = ifcopenshell.util.element.get_parts(element)
            if parts:
                index = get_max_index(parts)
                add_linked_aggregate_pset(element, index)
                index += 1
                for part in parts:
                    if part.is_a("IfcElementAssembly"):
                        select_objects_and_add_data(part)
                    else:
                        index = add_linked_aggregate_pset(part, index)
                    obj = tool.Ifc.get_object(part)
                    obj.select_set(True)

        def add_linked_aggregate_pset(element, index):
            pset = ifcopenshell.util.element.get_pset(element, self.pset_name)
            if index == 0:
                properties = {"Index": index, "Name": element.Name, "Aggregate_Index": 0}
            else:
                properties = {"Index": index}

            if not pset:
                pset = ifcopenshell.api.pset.add_pset(ifc_file, product=element, name=self.pset_name)
                ifcopenshell.api.pset.edit_pset(
                    ifc_file,
                    pset=pset,
                    properties=properties,
                )
                index += 1
            return index

        def add_linked_aggregate_group(element: ifcopenshell.entity_instance) -> None:
            linked_aggregate_group = None
            product_groups_name = [
                r.RelatingGroup.Name
                for r in getattr(element, "HasAssignments", []) or []
                if r.is_a("IfcRelAssignsToGroup")
            ]
            if self.group_name in product_groups_name:
                return

            linked_aggregate_group = ifcopenshell.api.group.add_group(ifc_file, name=self.group_name)
            ifcopenshell.api.group.assign_group(ifc_file, products=[element], group=linked_aggregate_group)

        def custom_incremental_naming_for_element_assembly(old_to_new: OldToNewType) -> None:
            for new in old_to_new.values():
                if new[0].is_a("IfcElementAssembly"):
                    pset = ifcopenshell.util.element.get_pset(new[0], "BBIM_Linked_Aggregate")
                    new_obj = tool.Ifc.get_object(new[0])
                    new_obj.name = f"{pset['Name']}_{pset['Aggregate_Index']:02d}"

        def get_max_index(parts):
            psets = [
                ifcopenshell.util.element.get_pset(p, "BBIM_Linked_Aggregate")
                for p in parts
                if ifcopenshell.util.element.get_pset(p, "BBIM_Linked_Aggregate")
            ]
            if psets:
                index = max([i["Index"] for i in psets if i])
                return index
            else:
                return 0

        def copy_linked_aggregate_data(old_to_new):
            for old, new in old_to_new.items():
                if new[0].is_a("IfcElementAssembly"):
                    linked_aggregate_group = [
                        r.RelatingGroup
                        for r in getattr(old, "HasAssignments", []) or []
                        if r.is_a("IfcRelAssignsToGroup")
                        if "BBIM_Linked_Aggregate" in r.RelatingGroup.Name
                    ]
                    if linked_aggregate_group:
                        ifcopenshell.api.group.assign_group(ifc_file, group=linked_aggregate_group[0], products=new)

                pset = ifcopenshell.util.element.get_pset(old, "BBIM_Linked_Aggregate")
                if pset:
                    new_pset = ifcopenshell.api.pset.add_pset(ifc_file, product=new[0], name=self.pset_name)
                    if pset["Index"] == 0:
                        group_elements = []
                        if new[0].is_a("IfcElementAssembly"):
                            group_elements = next(
                                (
                                    r.RelatedObjects
                                    for r in getattr(new[0], "HasAssignments", []) or []
                                    if r.is_a("IfcRelAssignsToGroup")
                                    and "BBIM_Linked_Aggregate" in r.RelatingGroup.Name
                                ),
                                [],
                            )
                        properties = {
                            "Index": pset["Index"],
                            "Name": pset["Name"],
                            "Aggregate_Index": len(group_elements) - 1 if group_elements else 0,
                        }
                    else:
                        properties = {"Index": pset["Index"]}

                    ifcopenshell.api.pset.edit_pset(
                        ifc_file,
                        pset=new_pset,
                        properties=properties,
                    )

        def get_location_from_3d_cursor(old_to_new, aggregate):
            base_obj = tool.Ifc.get_object(aggregate)
            base_obj_location = base_obj.location.copy()

            for new in old_to_new.values():
                new_obj = tool.Ifc.get_object(new[0])
                location_diff = new_obj.location - base_obj_location
                new_obj.location = context.scene.cursor.location + location_diff

        # Process multiple selected aggregates
        selected_aggregates = []
        for obj in context.selected_objects:
            selected_element = tool.Ifc.get_entity(obj)
            if not selected_element:
                continue

            # Find the aggregate element
            if selected_element.is_a("IfcElementAssembly"):
                selected_aggregates.append(selected_element)
            elif selected_element.Decomposes:
                if selected_element.Decomposes[0].RelatingObject.is_a("IfcElementAssembly"):
                    selected_aggregates.append(selected_element.Decomposes[0].RelatingObject)

        # Remove duplicates
        selected_aggregates = list(set(selected_aggregates))

        if not selected_aggregates:
            self.report({"INFO"}, "No Linked Aggregates selected.")
            return {"FINISHED"}

        # Deselect all first
        bpy.ops.object.select_all(action="DESELECT")

        # Process each selected aggregate
        for aggregate in selected_aggregates:
            aggregate_obj = tool.Ifc.get_object(aggregate)

            # Select and prepare the aggregate for duplication
            select_objects_and_add_data(aggregate)

            # Duplicate the aggregate
            old_to_new = OverrideDuplicateMove.execute_ifc_duplicate_operator(self, context, linked=True)
            all_old_to_new.update(old_to_new)  # Collect all duplicates

            # Recreate aggregate structure
            tool.Root.recreate_aggregate(old_to_new)

            # Copy linked aggregate data
            copy_linked_aggregate_data(old_to_new)

            # Apply custom naming
            custom_incremental_naming_for_element_assembly(old_to_new)

            # Apply 3D cursor location if requested
            if location_from_3d_cursor:
                get_location_from_3d_cursor(old_to_new, aggregate)

            # Deselect for next iteration
            bpy.ops.object.select_all(action="DESELECT")

        # Select all newly created aggregates
        for aggregate in selected_aggregates:
            if aggregate in all_old_to_new:
                new_aggregate = all_old_to_new[aggregate][0]
                new_aggregate_obj = tool.Ifc.get_object(new_aggregate)
                if new_aggregate_obj:
                    new_aggregate_obj.select_set(True)

        # Set active object to the first new aggregate
        if all_old_to_new:
            first_new_aggregate = next(iter(all_old_to_new.values()))[0]
            context.view_layer.objects.active = tool.Ifc.get_object(first_new_aggregate)

        bonsai.bim.handler.refresh_ui_data()

        return all_old_to_new


class DuplicateLinkedAggregateTo3dCursor(bpy.types.Operator):
    bl_idname = "bim.duplicate_linked_aggregate_to_3d_cursor"
    bl_label = "IFC Duplicate Linked Aggregate to 3d Cursor"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    def execute(self, context):
        return OverrideDuplicateMove.execute_duplicate_operator(self, context, linked=False)

    def _execute(self, context):
        return DuplicateMoveLinkedAggregate.execute_ifc_duplicate_linked_aggregate_operator(
            self, context, location_from_3d_cursor=True
        )


class RefreshLinkedAggregate(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.refresh_linked_aggregate"
    bl_label = "IFC Refresh Linked Aggregate"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    def _execute(self, context):
        self.new_active_obj = None
        self.group_name = "BBIM_Linked_Aggregate"
        self.pset_name = "BBIM_Linked_Aggregate"
        refresh_start_time = time()
        old_to_new = {}
        original_data: dict[int, dict[int, dict[str, Any]]] = {}

        # Define all nested functions FIRST
        def delete_objects(element: ifcopenshell.entity_instance) -> None:
            """Remove IfcElementAssembly and it's parts."""
            parts = ifcopenshell.util.element.get_parts(element)
            if parts:
                for part in parts:
                    if part.is_a("IfcElementAssembly"):
                        delete_objects(part)
                        continue

                    tool.Geometry.delete_ifc_object(tool.Ifc.get_object(part))

            tool.Geometry.delete_ifc_object(tool.Ifc.get_object(element))

        def get_assignments(element: ifcopenshell.entity_instance) -> Sequence[ifcopenshell.entity_instance]:
            annotations = []
            inverse = list(tool.Ifc.get().get_inverse(element))
            assignments = [a for a in inverse if a.is_a("IfcRelAssignsToProduct")]
            if not assignments:
                pass
            else:
                for assignment in assignments:
                    annotations = assignment.RelatedObjects
            return annotations

        def assign_to_annotations(obj: bpy.types.Object, assignments: Sequence[ifcopenshell.entity_instance]) -> None:
            ifc_file = tool.Ifc.get()
            for assignment in assignments:
                product = tool.Ifc.get_entity(obj)
                annotation = tool.Ifc.get_object(assignment)
                if annotation:
                    bonsai.core.drawing.edit_assigned_product(tool.Ifc, tool.Drawing, obj=annotation, product=product)
                else:
                    existing_product = tool.Drawing.get_assigned_product(assignment)
                    if existing_product != product:
                        if existing_product:
                            ifcopenshell.api.drawing.unassign_product(
                                ifc_file, relating_product=existing_product, related_object=assignment
                            )
                        if product:
                            ifcopenshell.api.drawing.assign_product(
                                ifc_file, relating_product=product, related_object=assignment
                            )
                tool.Blender.update_viewport()

        def get_original_data(element: ifcopenshell.entity_instance) -> dict[int, dict[int, dict[str, Any]]]:
            group: int = next(
                r.RelatingGroup
                for r in getattr(element, "HasAssignments", []) or []
                if r.is_a("IfcRelAssignsToGroup")
                if self.group_name in r.RelatingGroup.Name
            ).id()

            # Initialize if not exists
            if group not in original_data:
                original_data[group] = {}

            pset: dict[str, Any] = ifcopenshell.util.element.get_pset(element, self.pset_name)
            index: int = pset["Index"]
            annotations = get_assignments(element)
            container = ifcopenshell.util.element.get_container(element)
            original_data[group][index] = {
                "Name": pset["Name"],
                "Aggregate_Index": pset["Aggregate_Index"],
                "Assignment": annotations,
                "Container": container,
            }

            parts = ifcopenshell.util.element.get_parts(element)
            if parts:
                for part in parts:
                    if part.is_a("IfcElementAssembly"):
                        # Recursively collect data from nested assemblies
                        nested_data = get_original_data(part)
                        # Merge nested data into original_data
                        for nested_group_id, nested_group_data in nested_data.items():
                            if nested_group_id not in original_data:
                                original_data[nested_group_id] = {}
                            original_data[nested_group_id].update(nested_group_data)
                    else:
                        try:
                            pset = ifcopenshell.util.element.get_pset(part, self.pset_name)
                        except:
                            continue
                        if pset:
                            index = pset["Index"]
                            annotations = get_assignments(part)
                            original_data[group][index] = {
                                "Name": tool.Ifc.get_object(part).name,
                                "Assignment": annotations,
                            }

            return original_data

        def set_original_data(obj: bpy.types.Object, original_data: dict[int, dict[int, str]]) -> None:
            element = tool.Ifc.get_entity(obj)
            aggregate = ifcopenshell.util.element.get_aggregate(element)
            if ifcopenshell.util.element.get_parts(
                element
            ):  # if element has parts it means it is the base of and aggregate or sub-aggregate
                aggregate = element

            # Get the new group
            new_group_entity = next(
                (
                    r.RelatingGroup
                    for r in getattr(aggregate, "HasAssignments", []) or []
                    if r.is_a("IfcRelAssignsToGroup")
                    if self.group_name in r.RelatingGroup.Name
                ),
                None,
            )

            if not new_group_entity:
                return

            pset = ifcopenshell.util.element.get_pset(element, self.pset_name)
            if not pset:
                return

            index = pset["Index"]

            # Find the matching old group by looking for the same aggregate name
            matching_group_id = None
            if index == 0:
                # This is a root assembly - find by Name
                aggregate_name = pset.get("Name")
                for group_id, group_data in original_data.items():
                    if 0 in group_data and group_data[0].get("Name") == aggregate_name:
                        matching_group_id = group_id
                        break
            else:
                # This is a part - find the group that has this index
                for group_id, group_data in original_data.items():
                    if index in group_data:
                        matching_group_id = group_id
                        break

            if matching_group_id is None:
                return

            if index == 0:
                obj.name = pset["Name"] + "_" + str(original_data[matching_group_id][index]["Aggregate_Index"])
                ifc_file = tool.Ifc.get()
                ifcopenshell.api.pset.edit_pset(
                    ifc_file,
                    ifc_file.by_id(pset["id"]),
                    properties={"Aggregate_Index": int(original_data[matching_group_id][index]["Aggregate_Index"])},
                )

                # Only assign container if element is not already aggregated under another element
                # Aggregated elements should not be in the spatial structure
                if not ifcopenshell.util.element.get_aggregate(element):
                    bonsai.core.spatial.assign_container(
                        tool.Ifc,
                        tool.Collector,
                        tool.Spatial,
                        container=original_data[matching_group_id][index]["Container"],
                        objs=[obj],
                    )
                    for part in ifcopenshell.util.element.get_parts(tool.Ifc.get_entity(obj)):
                        tool.Collector.assign(tool.Ifc.get_object(part))

                assignments = original_data[matching_group_id][index]["Assignment"]
                if assignments:
                    assign_to_annotations(obj, assignments)
            else:
                try:
                    obj.name = original_data[matching_group_id][index]["Name"]
                except:
                    pass
                try:
                    assignments = original_data[matching_group_id][index]["Assignment"]
                except:
                    assignments = []
                if assignments:
                    assign_to_annotations(obj, assignments)

        def get_original_matrix(
            element: ifcopenshell.entity_instance, base_instance: ifcopenshell.entity_instance
        ) -> tuple[Matrix, tuple[Vector, Quaternion, Vector]]:
            selected_obj = tool.Ifc.get_object(base_instance)
            selected_matrix = selected_obj.matrix_world
            object_duplicate = tool.Ifc.get_object(element)
            duplicate_matrix = object_duplicate.matrix_world.decompose()

            return selected_matrix, duplicate_matrix

        def set_new_matrix(
            selected_matrix: Matrix, duplicate_matrix: tuple[Vector, Quaternion, Vector], old_to_new: dict
        ) -> None:
            for old, new in old_to_new.items():
                new_obj = tool.Ifc.get_object(new[0])
                new_base_matrix = Matrix.LocRotScale(*duplicate_matrix)
                matrix_diff = Matrix.inverted(selected_matrix) @ new_obj.matrix_world
                new_obj_matrix = new_base_matrix @ matrix_diff
                new_obj.matrix_world = new_obj_matrix

        def get_element_assembly(element: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
            if element.is_a("IfcElementAssembly"):
                return element
            elif element.Decomposes:
                if element.Decomposes[0].RelatingObject.is_a("IfcElementAssembly"):
                    element = element.Decomposes[0].RelatingObject
                    return element
            else:
                return None

        def handle_selection(
            selected_objs: list[bpy.types.Object],
        ) -> tuple[list[int], list[ifcopenshell.entity_instance]]:
            selected_elements = [tool.Ifc.get_entity(selected_obj) for selected_obj in selected_objs]
            if None in selected_elements:
                self.report({"INFO"}, "Object has no Ifc Metadata.")
                return None, None

            selected_parents = []
            for selected_element in selected_elements:
                selected_element = get_element_assembly(selected_element)
                if not selected_element:
                    self.report({"INFO"}, "Object is not part of a IfcElementAssembly.")
                    return None, None
                selected_parents.append(selected_element)

            selected_parents = list(set(selected_parents))
            linked_aggregate_groups = []
            for selected_element in selected_parents:
                product_linked_agg_group = [
                    r.RelatingGroup
                    for r in getattr(selected_element, "HasAssignments", []) or []
                    if r.is_a("IfcRelAssignsToGroup")
                    if self.group_name in r.RelatingGroup.Name
                ]
                try:
                    linked_aggregate_groups.append(product_linked_agg_group[0].id())
                except:
                    self.report({"INFO"}, "Object is not part of a Linked Aggregate.")
                    return None, None

            return list(set(linked_aggregate_groups)), selected_parents

        active_element = tool.Ifc.get_entity(context.active_object)
        if not active_element:
            self.report({"INFO"}, "Object has no Ifc metadata.")
            return {"FINISHED"}

        active_element = get_element_assembly(active_element)
        selected_objs = context.selected_objects
        linked_aggregate_groups, selected_parents = handle_selection(selected_objs)
        if not linked_aggregate_groups or not selected_parents:
            return {"FINISHED"}

        if len(linked_aggregate_groups) > 1:
            if len(selected_parents) != len(linked_aggregate_groups):
                self.report(
                    {"INFO"},
                    "Select only one object from each Linked Aggregate or multiple objects from the same Linked Aggregate.",
                )
                return {"FINISHED"}

        for group in linked_aggregate_groups:
            elements = tool.Drawing.get_group_elements(tool.Ifc.get().by_id(group))
            if len(linked_aggregate_groups) > 1:
                base_instance = next(e for e in elements if e in selected_parents)
                instances_to_refresh = elements

            elif (len(linked_aggregate_groups) == 1) and (len(selected_parents) > 1):
                base_instance = active_element
                instances_to_refresh = [element for element in elements if element in selected_parents]

            else:
                base_instance = active_element
                instances_to_refresh = elements

            base_pset = ifcopenshell.util.element.get_pset(base_instance, self.pset_name)
            base_obj = tool.Ifc.get_object(base_instance)
            base_obj.name = base_pset["Name"] + "_" + str(base_pset["Aggregate_Index"])

            for element in instances_to_refresh:
                if element.GlobalId == base_instance.GlobalId:
                    continue

                element_aggregate = ifcopenshell.util.element.get_aggregate(element)

                selected_matrix, duplicate_matrix = get_original_matrix(element, base_instance)

                # Merge data instead of overwriting
                element_original_data = get_original_data(element)
                for group_id, group_data in element_original_data.items():
                    if group_id not in original_data:
                        original_data[group_id] = {}
                    original_data[group_id].update(group_data)

                delete_objects(element)

                for obj in context.selected_objects:
                    obj.select_set(False)

                tool.Ifc.get_object(base_instance).select_set(True)

                old_to_new = DuplicateMoveLinkedAggregate.execute_ifc_duplicate_linked_aggregate_operator(self, context)

                set_new_matrix(selected_matrix, duplicate_matrix, old_to_new)

                for old, new in old_to_new.items():
                    if element_aggregate and new[0].is_a("IfcElementAssembly") and old == base_instance:
                        new_aggregate = ifcopenshell.util.element.get_aggregate(new[0])

                        if not new_aggregate:
                            bonsai.core.aggregate.assign_object(
                                tool.Ifc,
                                tool.Aggregate,
                                tool.Collector,
                                relating_obj=tool.Ifc.get_object(element_aggregate),
                                related_obj=tool.Ifc.get_object(new[0]),
                            )

                for old, new in old_to_new.items():
                    new_obj = tool.Ifc.get_object(new[0])
                    set_original_data(new_obj, original_data)

        bonsai.bim.handler.refresh_ui_data()

        operator_time = time() - refresh_start_time
        if operator_time > 10:
            self.report({"INFO"}, "Refresh Aggregate was finished in {:.2f} seconds".format(operator_time))
        return {"FINISHED"}


class OverrideJoin(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.override_object_join"
    bl_label = "IFC Join"
    blender_op = bpy.ops.mesh.separate.get_rna_type()  # ty: ignore[missing-argument]
    bl_description = (
        blender_op.description
        + ".\nAlso makes sure changes are in sync with IFC."
        + "\n\nJoining IFC object into another IFC object/Blender object will "
        + "only merge their current representations and will remove joined object from IFC. "
        + "Representation items are ignored for this case."
        + "\n\nJoining representation items only supported for joining with other representation items "
        + "of the same representation (only mesh-like items supported currently) "
        + "or with non-IFC Blender objects."
    )
    bl_options = {"REGISTER", "UNDO"}

    target: bpy.types.Object
    target_element: ifcopenshell.entity_instance

    @classmethod
    def poll(cls, context):
        if not bpy.ops.object.join.poll():  # ty: ignore[missing-argument]
            cls.poll_message_set("Active object is not EDITable.")
            return False
        if not context.selected_editable_objects:
            cls.poll_message_set("No objects are selected.")
            return False
        return True

    def invoke(self, context, event):
        if not tool.Ifc.get():
            return bpy.ops.object.join()
        return self.execute(context)

    def _execute(self, context):
        if not tool.Ifc.get():
            return bpy.ops.object.join()

        assert context.active_object
        self.target = context.active_object
        self.target_type = self.target.type

        if not any(obj.type == self.target_type and obj != self.target for obj in context.selected_editable_objects):
            self.report({"ERROR"}, f"No additional objects of type '{self.target_type}' selected to join.")
            return {"CANCELLED"}

        if tool.Geometry.is_representation_item(self.target):
            return self.join_item(context)
        elif target_element := tool.Ifc.get_entity(self.target):
            self.target_element = target_element
            return self.join_ifc_obj(context)
        return self.join_blender_obj(context)

    def join_item(self, context: bpy.types.Context) -> None:
        assert context.view_layer
        props = tool.Geometry.get_geometry_props()
        ifc_file = tool.Ifc.get()
        item = tool.Geometry.get_active_representation(self.target)
        assert item
        if tool.Geometry.is_meshlike_item(item):
            tool.Geometry.dissolve_triangulated_edges(self.target)
            item_objs = [i.obj for i in props.item_objs if i.obj]
            joined_ifc_item_objs: list[bpy.types.Object] = []
            for selected_obj in context.selected_editable_objects:
                if selected_obj in item_objs:
                    if selected_obj != self.target:
                        tool.Geometry.dissolve_triangulated_edges(selected_obj)
                        joined_ifc_item_objs.append(selected_obj)
                elif not tool.Ifc.get_entity(selected_obj) and selected_obj.type == self.target_type:
                    # Allow joining with non-ifc Blender objects.
                    pass
                else:
                    selected_obj.select_set(False)

            bpy.ops.object.join()
            new_item = tool.Geometry.edit_meshlike_item(self.target)
            for joined_obj in joined_ifc_item_objs:
                tool.Geometry.delete_ifc_item(joined_obj)

            # Refresh `item_objs`.
            items_data = {i.obj: i.ifc_definition_id for i in props.item_objs if i.obj}
            props.item_objs.clear()
            if new_item:
                items_data[self.target] = new_item.id()
            for obj, ifc_id in items_data.items():
                props.add_item_object(obj, ifc_file.by_id(ifc_id))

            if new_item is None:
                tool.Root.reload_item_decorator()
                return

            assert (rep_obj := props.representation_obj)
            tool.Geometry.reload_representation(rep_obj)
            context.view_layer.update()
            tool.Root.reload_item_decorator()
        else:
            self.report(
                {"WARNING"},
                f"Unsupported type of item to join: {item}. Currently only mesh-like items are supported.",
            )

    def join_ifc_obj(self, context: bpy.types.Context) -> None:
        ifc_file = tool.Ifc.get()
        builder = ShapeBuilder(ifc_file)
        si_conversion = ifcopenshell.util.unit.calculate_unit_scale(ifc_file)
        representation = tool.Geometry.get_active_representation(self.target)
        assert representation
        representation_type = representation.RepresentationType
        if representation_type in ("Tessellation", "Brep"):
            for obj in context.selected_editable_objects:
                if obj == self.target:
                    continue
                if obj.type != self.target_type:
                    # Should be safe to pass to object.join, but need to skip bim.update_representation.
                    obj.select_set(False)
                    continue
                element = tool.Ifc.get_entity(obj)
                if element:
                    ifcopenshell.api.root.remove_product(ifc_file, product=element)
                elif tool.Geometry.is_representation_item(obj):
                    obj.select_set(False)
            bpy.ops.object.join()
            bpy.ops.bim.update_representation(obj=self.target.name, ifc_representation_class="")
        else:
            # Could support it but need to make sure all objects are on the same plane.
            if representation_type == "Curve2D":
                self.report({"ERROR"}, "Joining representation of type Curve2D is not supported.")
                return

            M_TRANSLATION = (slice(0, 3), 3)
            target_placement = np.array(self.target.matrix_world)
            target_placement[M_TRANSLATION] /= si_conversion

            def apply_placement(
                local_pos: npt.NDArray[np.float64], obj_placement: ifcopenshell.util.placement.MatrixType
            ) -> npt.NDArray[np.float64]:
                position = obj_placement @ local_pos
                position = np.linalg.inv(target_placement) @ position
                return position

            items = list(representation.Items)
            skipped_objects = []
            for obj in context.selected_editable_objects:
                if obj == self.target:
                    continue
                if obj.type != self.target_type:
                    obj.select_set(False)
                    continue
                element = tool.Ifc.get_entity(obj)

                # Non IFC elements cannot be joined since we cannot guarantee SweptSolid compliance
                # This check also is also needed to skip representation items.
                if not element:
                    obj.select_set(False)
                    continue

                # Only objects of the same representation type can be joined
                obj_rep = tool.Geometry.get_active_representation(obj)
                assert obj_rep
                if obj_rep.RepresentationType != representation_type:
                    obj.select_set(False)
                    skipped_objects.append((obj.name, obj_rep.RepresentationType))
                    continue

                placement = np.array(obj.matrix_world)
                placement[M_TRANSLATION] /= si_conversion

                rep_items = list(obj_rep.Items)
                curve_set_items = {}
                curve_set_mapping = {}

                supported_item_types = ("IfcSweptAreaSolid", "IfcIndexedPolyCurve", "IfcGeometricCurveSet")

                def validate_item(item: ifcopenshell.entity_instance) -> bool:
                    return any(item.is_a(ifc_class) for ifc_class in supported_item_types)

                error_msg = "Unsupported representation item type for joining: {}."
                for item in rep_items:
                    item_class = item.is_a()
                    if not validate_item(item):
                        self.report({"ERROR"}, error_msg.format(item_class))
                        return
                    if item_class == "IfcGeometricCurveSet":
                        sub_items = item.Elements
                        for sub_item in item.Elements:
                            if not validate_item(sub_item):
                                self.report({"ERROR"}, error_msg.format(sub_item.is_a()))
                                return
                        rep_items.extend(sub_items)
                        for sub_item in sub_items:
                            curve_set_items[sub_item] = item

                processed_point_lists = {}
                for item in rep_items:
                    item_class = item.is_a()

                    if item_class == "IfcGeometricCurveSet":
                        copied_item = ifc_file.create_entity("IfcGeometricCurveSet", Elements=())
                    elif item_class == "IfcIndexedPolyCurve":
                        # Process points lists separately as they tend to be reused.
                        copied_item = ifcopenshell.util.element.copy_deep(
                            ifc_file, item, exclude=("IfcCartesianPointList",)
                        )
                        new_points = processed_point_lists.get(points := item.Points)
                        if new_points is None:
                            new_points = ifcopenshell.util.element.copy_deep(ifc_file, points)
                            dim = item.Dim
                            append_coord = (1.0,) if dim == 3 else (0.0, 1.0)
                            coords = points.CoordList
                            points.CoordList = [
                                apply_placement(np.append(c, append_coord), placement).tolist()[:3] for c in coords
                            ]
                            processed_point_lists[points] = new_points
                        item.Points = new_points
                    else:
                        copied_item = ifcopenshell.util.element.copy_deep(ifc_file, item)

                    for style in item.StyledByItem:
                        copied_style = ifcopenshell.util.element.copy(ifc_file, style)
                        copied_style.Item = copied_item

                    if item.is_a("IfcSweptAreaSolid"):
                        if copied_item.Position:
                            position = ifcopenshell.util.placement.get_placement(copied_item.Position)
                        else:
                            position = np.eye(4, dtype=float)
                        position = apply_placement(position, placement)
                        copied_item.Position = builder.create_axis2_placement_3d_from_matrix(position)
                    elif item.is_a("IfcIndexedPolyCurve"):
                        curve_set = curve_set_items.get(item)
                        if curve_set:
                            new_curve_set = curve_set_mapping[curve_set]
                            new_curve_set.Elements = new_curve_set.Elements + (copied_item,)
                            continue  # Item is added to curve set items instead of representation items.

                    elif item_class == "IfcGeometricCurveSet":
                        curve_set_mapping[item] = copied_item
                    else:
                        assert False, f"Unexpected item type: {item.is_a()}. This is a bug."

                    items.append(copied_item)
                ifcopenshell.api.root.remove_product(ifc_file, product=element)
            if skipped_objects:
                skipped_info = ", ".join(f"'{name}' ({rep_type})" for name, rep_type in skipped_objects)
                self.report({"INFO"}, f"Skipped incompatible objects: {skipped_info}")
            representation.Items = items
            bpy.ops.object.join()
            core.switch_representation(
                tool.Ifc,
                tool.Geometry,
                obj=self.target,
                representation=representation,
                apply_openings=True,
            )

    def join_blender_obj(self, context: bpy.types.Context) -> None:
        ifc_file = tool.Ifc.get()
        for obj in context.selected_editable_objects:
            if obj.type != self.target_type:
                continue
            # TODO Properly handle element types, grid axes, and representation items
            element = tool.Ifc.get_entity(obj)
            if element:
                ifcopenshell.api.root.remove_product(ifc_file, product=element)
            elif tool.Geometry.is_representation_item(obj):
                obj.select_set(False)
        bpy.ops.object.join()


class OverridePasteBuffer(bpy.types.Operator):
    bl_idname = "bim.override_paste_buffer"
    bl_label = "IFC Paste BIM Objects"
    bl_description = (
        "Paste objects from the internal clipboard.\n\n"
        "Note that pasted objects will be unliked from IFC, so some IFC data will be lost (psets, materials, etc).\n"
        "To paste object and keep IFC data use 'IFC Duplicate Objects'.\n\n"
        "If working in Bonsai, to prevent issues this operator must be always used instead of the default Blender 'Paste Objects'."
    )
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        previously_selected_objects = set(context.selected_objects)
        bpy.ops.view3d.pastebuffer()

        # If object selection did not change, then there were no objects to paste.
        # Then exist early to prevent unlinking previously selected objects.
        pasted_objects = context.selected_objects
        if previously_selected_objects == set(pasted_objects):
            self.report({"INFO"}, "No objects to paste.")
            return {"FINISHED"}

        for obj in pasted_objects:
            # Pasted objects may come from another Blender session, or even
            # from the same session where the original object has since
            # been deleted. As the source element may not exist, paste will
            # always unlink the element. If you want to duplicate an
            # element, use the duplicate commands.
            tool.Root.unlink_object(obj)
        self.report({"INFO"}, f"{len(pasted_objects)} object(s) pasted and unlinked from IFC.")
        return {"FINISHED"}


class OverrideEscape(bpy.types.Operator):
    bl_idname = "bim.override_escape"
    bl_label = "Override Escape"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = tool.Geometry.get_geometry_props()
        if props.mode == "ITEM":
            tool.Geometry.disable_item_mode()
        elif props.mode == "EDIT":
            bpy.ops.bim.override_mode_set_object("INVOKE_DEFAULT", should_save=False)
            tool.Geometry.disable_item_mode()
        elif tool.Model.get_model_props().openings:
            bpy.ops.bim.hide_all_openings()
        elif tool.Aggregate.get_aggregate_props().in_aggregate_mode:
            bpy.ops.bim.disable_aggregate_mode()
        elif preview_base.try_cancel_active_preview(context):
            pass
        elif active_object := context.active_object:
            if tool.Blender.Modifier.try_canceling_editing_modifier_parameters_or_path(active_object):
                pass
        return {"FINISHED"}


class OverrideModeSetEdit(bpy.types.Operator, tool.Ifc.Operator):
    bl_description = "Switch from Object to Item to Edit mode"
    bl_idname = "bim.override_mode_set_edit"
    bl_label = "IFC Mode Set Edit"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        return IfcStore.execute_ifc_operator(self, context, event, method="INVOKE")

    def _invoke(self, context, event):
        if not tool.Ifc.get():
            return tool.Blender.toggle_edit_mode(context)
        return self.execute(context)

    def _execute(self, context):
        selected_objs = context.selected_objects  # Purposely exclude active object
        aprops = tool.Aggregate.get_aggregate_props()
        nprops = tool.Nest.get_nest_props()

        if self.has_aggregates(selected_objs):
            bonsai.core.aggregate.enter_aggregate_mode(tool.Aggregate, context.active_object)
            return {"FINISHED"}

        if self.has_nests(selected_objs):
            if not nprops.in_nest_mode:
                bonsai.core.nest.enable_nest_mode(tool.Nest, context.active_object)
                return {"FINISHED"}

        if len(selected_objs) == 1 and context.active_object == selected_objs[0]:
            self.handle_single_object(context, context.active_object)
        elif len(selected_objs) == 0:
            if aprops.in_aggregate_mode:
                gprops = tool.Geometry.get_geometry_props()
                if gprops.representation_obj:
                    tool.Geometry.disable_item_mode()
                    if active_obj := bpy.context.active_object:
                        active_obj.select_set(False)
                else:
                    bonsai.core.aggregate.exit_aggregate_mode(tool.Aggregate)
                return {"FINISHED"}
            if nprops.in_nest_mode:
                bonsai.core.nest.disable_nest_mode(tool.Nest)
                return {"FINISHED"}
            tool.Geometry.disable_item_mode()
        elif len(selected_objs) > 1:
            self.handle_multiple_selected_objects(context)

    def handle_single_object(self, context: bpy.types.Context, obj: bpy.types.Object) -> None:
        element = tool.Ifc.get_entity(obj)
        props = tool.Geometry.get_geometry_props()
        pprops = tool.Project.get_project_props()
        aprops = tool.Aggregate.get_aggregate_props()
        if obj == props.representation_obj:
            self.report({"ERROR"}, f"Element '{obj.name}' is in item mode and cannot be edited directly")
        elif obj in [o.obj for o in aprops.not_editing_objects]:
            obj.select_set(False)
            self.report(
                {"ERROR"}, f"Element '{obj.name}' does not belong to this aggregate and cannot be edited directly"
            )
        elif obj in pprops.clipping_planes_objs:
            self.report({"ERROR"}, "Clipping planes cannot be edited")
        elif element:
            if not obj.data or obj.type not in ("MESH", "CURVE"):
                self.report({"INFO"}, "No geometry to edit")
            elif tool.Geometry.is_locked(element):
                self.report({"ERROR"}, lock_error_message(obj.name))
            elif obj.data and tool.Geometry.is_profile_based(obj.data):
                bpy.ops.bim.hotkey(hotkey="S_E")
            elif element.is_a("IfcRelSpaceBoundary"):
                bpy.ops.bim.enable_editing_boundary_geometry()
            elif element.is_a("IfcGridAxis"):
                self.enable_edit_mode(context)
            elif tool.Blender.Modifier.try_applying_edit_mode(obj, element):
                pass
            else:
                bpy.ops.bim.import_representation_items()
        elif tool.Geometry.is_representation_item(obj):
            self.enable_editing_representation_item(context, obj)
        else:  # A regular Blender object
            self.enable_edit_mode(context)

    def handle_multiple_selected_objects(self, context: bpy.types.Context) -> Union[None, set[str]]:
        selected_objs = context.selected_objects
        if all(tool.Geometry.is_representation_item(o) for o in selected_objs):
            self.enable_editing_representation_items(context, selected_objs)
            return
        obj = context.active_object
        if obj and (tool.Ifc.get_entity(obj) or tool.Geometry.is_representation_item(obj)):
            tool.Blender.select_and_activate_single_object(context, obj)
            self.handle_single_object(context, obj)
        else:
            blender_objs = []
            ifc_objs = []
            for selected_obj in tool.Blender.get_selected_objects():
                if tool.Ifc.get_entity(selected_obj) or tool.Geometry.is_representation_item(selected_obj):
                    ifc_objs.append(selected_obj)
                else:
                    blender_objs.append(selected_obj)

                if blender_objs:
                    for obj in ifc_objs:
                        obj.select_set(False)
                    context.view_layer.objects.active = blender_objs[0]
                    blender_objs[0].select_set(True)
                    return tool.Blender.toggle_edit_mode(context)
                elif ifc_objs:
                    obj = ifc_objs[0]
                    tool.Blender.select_and_activate_single_object(context, obj)
                    self.handle_single_object(context, obj)

    def enable_editing_representation_item(self, context: bpy.types.Context, obj: bpy.types.Object) -> None:
        kind = self.prepare_item_for_editing(obj)
        if kind is None:
            return
        if kind == "MESH":
            tool.Blender.select_and_activate_single_object(context, obj)
        self.enable_edit_mode(context)
        if kind == "PROFILE":
            ProfileDecorator.install(context)
            if not bpy.app.background:
                tool.Blender.set_viewport_tool("bim.cad_tool")

    def enable_editing_representation_items(self, context: bpy.types.Context, objs: list[bpy.types.Object]) -> None:
        """Edit several representation items at once, in Blender's multi-object edit mode."""
        mesh_objs: list[bpy.types.Object] = []
        profile_objs: list[bpy.types.Object] = []
        for obj in objs:
            kind = self.prepare_item_for_editing(obj)
            if kind == "MESH":
                mesh_objs.append(obj)
            elif kind == "PROFILE":
                profile_objs.append(obj)
        editable_objs = mesh_objs + profile_objs
        if not editable_objs:
            return
        for obj in context.selected_objects:
            obj.select_set(obj in editable_objs)
        if context.active_object not in editable_objs:
            context.view_layer.objects.active = editable_objs[0]
        self.enable_edit_mode(context)
        if profile_objs:
            ProfileDecorator.install(context, objects=profile_objs)
            if not bpy.app.background:
                tool.Blender.set_viewport_tool("bim.cad_tool")

    def prepare_item_for_editing(self, obj: bpy.types.Object) -> Union[Literal["MESH", "PROFILE"], None]:
        """Load the item's editable geometry into ``obj``.

        :return: "MESH" if the item is edited as a mesh, "PROFILE" if as a profile or curve,
            or ``None`` if it can't be edited, in which case ``obj`` is deselected.
        """
        item = tool.Geometry.get_active_representation(obj)
        assert item
        element = tool.Ifc.get_entity(tool.Geometry.get_geometry_props().representation_obj)
        if tool.Geometry.is_meshlike_item(item):
            tool.Geometry.dissolve_triangulated_edges(obj)
            assert isinstance(mesh := obj.data, bpy.types.Mesh)
            props = tool.Geometry.get_mesh_props(mesh)
            props.mesh_checksum = tool.Geometry.get_mesh_checksum(mesh)
            return "MESH"
        elif (
            item.is_a("IfcSweptAreaSolid")
            and (usage := tool.Model.get_usage_type(element))
            and usage in ("LAYER1", "LAYER2")
        ):
            self.report({"INFO"}, f"Parametric {usage} elements cannot be edited directly")
            obj.select_set(False)
            return None
        elif item.is_a("IfcSweptAreaSolid"):
            tool.Geometry.sync_item_positions()
            res = tool.Model.import_profile((profile := item.SweptArea), obj=obj)
            if res is None:
                self.report(
                    {"INFO"},
                    f"Couldn't import profile, editing it directly is not yet supported. Failing profile: {profile}.",
                )
                obj.select_set(False)
                return None
        elif item.is_a("IfcAnnotationFillArea"):
            tool.Model.import_annotation_fill_area(item, obj=obj)
        elif tool.Geometry.is_curvelike_item(item):
            tool.Model.import_curve(item, obj=obj)
        else:
            self.report({"INFO"}, f"Editing {item.is_a()} geometry is not supported")
            return None
        tool.Ifc.link(item, obj.data)
        assert isinstance(mesh := obj.data, bpy.types.Mesh)
        if item.is_a("IfcSweptAreaSolid"):
            # So leaving edit mode can tell a moved profile from a reshaped one
            mesh["bbim_profile_co"] = [c for v in mesh.vertices for c in v.co]
            if item.is_a("IfcExtrudedAreaSolid"):
                tool.Model.add_extrusion_handle(obj, item)
            mesh["bbim_profile_topology"] = tool.Model.get_profile_topology(obj)
        # So leaving edit mode can tell an untouched profile from an edited one
        tool.Geometry.get_mesh_props(mesh).mesh_checksum = tool.Geometry.get_mesh_checksum(mesh)
        return "PROFILE"

    def enable_edit_mode(self, context: bpy.types.Context) -> Union[None, set[str]]:
        if tool.Blender.toggle_edit_mode(context) == {"CANCELLED"}:
            return {"CANCELLED"}
        props = tool.Geometry.get_geometry_props()
        props.is_changing_mode = True
        if props.mode != "EDIT":
            props.mode = "EDIT"
        props.is_changing_mode = False

    def has_aggregates(self, objs):
        for obj in objs:
            element = tool.Ifc.get_entity(obj)
            if not element or element.is_a("IfcSpatialElement"):
                continue
            aggregate = ifcopenshell.util.element.get_aggregate(element)
            parts = ifcopenshell.util.element.get_parts(element)
            props = tool.Aggregate.get_aggregate_props()
            if (aggregate or parts) and not props.in_aggregate_mode:
                return True
            elif element != tool.Ifc.get_entity(props.editing_aggregate) and aggregate != tool.Ifc.get_entity(
                props.editing_aggregate
            ):
                return True
            elif parts and aggregate == tool.Ifc.get_entity(props.editing_aggregate):
                return True
            else:
                return False

    def has_nests(self, objs):
        for obj in objs:
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            nest = ifcopenshell.util.element.get_nest(element)
            components = ifcopenshell.util.element.get_components(element)
            props = tool.Nest.get_nest_props()
            if (nest or components) and not props.in_nest_mode:
                return True
            else:
                return False


class OverrideModeSetObject(bpy.types.Operator, tool.Ifc.Operator):
    bl_description = "Switch from Edit to Item or Object mode"
    bl_idname = "bim.override_mode_set_object"
    bl_label = "IFC Mode Set Object"
    bl_options = {"REGISTER", "UNDO"}
    should_save: bpy.props.BoolProperty(name="Should Save", default=True)

    def invoke(self, context, event):
        return IfcStore.execute_ifc_operator(self, context, event, method="INVOKE")

    def _invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> set[str]:
        if not tool.Ifc.get():
            return tool.Blender.toggle_edit_mode(context)

        objects_in_mode = getattr(context, "objects_in_mode", None) or []
        edited_item_objs = [o for o in objects_in_mode if tool.Geometry.is_representation_item(o)]
        if not context.active_object:
            return {"FINISHED"}
        self.is_valid = True

        tool.Blender.toggle_edit_mode(context)

        props = tool.Geometry.get_geometry_props()
        props.is_changing_mode = True
        if props.representation_obj:
            if props.mode != "ITEM":
                props.mode = "ITEM"
        else:
            if props.mode != "OBJECT":
                props.mode = "OBJECT"
        props.is_changing_mode = False

        if context.active_object and self.should_save:
            element = tool.Ifc.get_entity(context.active_object)
            if element and element.is_a("IfcRelSpaceBoundary"):
                return bpy.ops.bim.edit_boundary_geometry()
            elif tool.Geometry.is_representation_item(context.active_object):
                item_objs = edited_item_objs or [context.active_object]
                is_saved = self.edit_representation_items(context, item_objs)
                if is_saved:
                    # If we just edited an opening's void item, persist the new shape onto the
                    # filling type's 'Reference' template so it survives type duplication/append/
                    # switching and propagates to siblings.
                    rep_obj = tool.Geometry.get_geometry_props().representation_obj
                    edited_element = tool.Ifc.get_entity(rep_obj) if rep_obj else None
                    if edited_element and edited_element.is_a("IfcOpeningElement"):
                        from bonsai.bim.module.model.opening import FilledOpeningGenerator

                        FilledOpeningGenerator().update_type_template_from_opening(edited_element)
                tool.Root.reload_item_decorator()
                if is_saved:
                    # So you can keep hitting tab to cycle out of edit mode
                    for obj in item_objs:
                        obj.select_set(False)
                    bpy.context.view_layer.objects.active = None
                return {"FINISHED"}

        objs = context.selected_objects or [context.active_object]

        self.edited_objs = []
        self.unchanged_objs_with_openings = []

        for obj in objs:
            if not obj:
                continue

            element = tool.Ifc.get_entity(obj)
            if not element:
                continue

            if tool.Profile.is_editing_profile():
                props = tool.Profile.get_profile_props()
                profile_id = props.active_profile_id
                if profile_id:
                    profile = tool.Ifc.get().by_id(profile_id)
                    if tool.Ifc.get_object(profile):  # We are editing an arbitrary profile
                        bpy.ops.bim.edit_arbitrary_profile()
                elif tool.Parametric.is_railing(element):
                    bpy.ops.bim.finish_editing_railing_path()
                elif tool.Parametric.is_roof(element):
                    bpy.ops.bim.finish_editing_roof_path()
                elif tool.Model.get_usage_type(element) == "PROFILE":
                    bpy.ops.bim.edit_extrusion_axis()
                # if in the process of editing arbitrary profile
                elif props.active_arbitrary_profile_id:
                    bpy.ops.bim.edit_arbitrary_profile()
                else:
                    bpy.ops.bim.edit_extrusion_profile()
                return self.execute(context)
            elif element.is_a("IfcGridAxis"):
                if not tool.Geometry.is_geometric_data(obj.data):
                    self.is_valid = False
                    self.should_save = False
                assert tool.Geometry.has_mesh_properties(obj.data)
                mesh_props = tool.Geometry.get_mesh_props(obj.data)
                if mesh_props.mesh_checksum != tool.Geometry.get_mesh_checksum(obj.data):
                    self.edited_objs.append(obj)
                else:
                    tool.Ifc.finish_edit(obj)

        return self.execute(context)

    def _execute(self, context):
        if not context.active_object:
            return {"FINISHED"}
        for obj in self.edited_objs:
            if self.should_save:
                bpy.ops.bim.update_representation(obj=obj.name, ifc_representation_class="")
                if getattr(tool.Ifc.get_entity(obj), "HasOpenings", False):
                    tool.Geometry.reload_representation(obj)
            else:
                tool.Geometry.reload_representation(obj)
            tool.Ifc.finish_edit(obj)

        for obj in self.unchanged_objs_with_openings:
            tool.Geometry.reload_representation(obj)
            tool.Ifc.finish_edit(obj)
        return {"FINISHED"}

    def edit_representation_items(self, context: bpy.types.Context, objs: list[bpy.types.Object]) -> bool:
        """Save the edited items. Every profile is checked before any item is saved.

        :return: ``True`` if every item was saved, ``False`` if some are back in edit mode to be fixed.
        """
        changed_objs: list[bpy.types.Object] = []
        unchanged_objs: list[bpy.types.Object] = []
        for obj in objs:
            if self.is_unchanged_item_edit(obj):
                unchanged_objs.append(obj)
            else:
                changed_objs.append(obj)

        plans = {obj: plan for obj in changed_objs if (plan := self.plan_profile_edit(obj))}
        if error := self.validate_profile_edits(changed_objs, plans):
            self.show_error(context, error)
            self.reenter_edit_mode(context, objs)
            return False

        ProfileDecorator.uninstall()

        # Moving a profile moves its item and its handle sets its depth, as the export only keeps the 2D shape
        is_moved = False
        is_extruded = False
        for obj, (offset, state, extrusion) in plans.items():
            is_moved |= self.move_item_with_profile(obj, offset)
            is_extruded |= self.edit_extrusion(obj, extrusion)
            if state != "RESHAPED":
                changed_objs.remove(obj)
                unchanged_objs.append(obj)
        if is_moved:
            tool.Geometry.sync_item_positions()

        for obj in unchanged_objs:
            item = tool.Geometry.get_active_representation(obj)
            assert item
            if not tool.Geometry.is_meshlike_item(item):
                # Swap the profile or curve back for the item's own geometry
                tool.Geometry.import_item(obj)

        failed_objs: list[bpy.types.Object] = []
        errors: list[str] = []
        for obj in changed_objs:
            if error := self.edit_representation_item(obj, reload=False):
                failed_objs.append(obj)
                errors.append(error if len(objs) == 1 else f"{obj.name}: {error}")

        if changed_objs or is_extruded:
            tool.Geometry.reload_representation(tool.Geometry.get_geometry_props().representation_obj)

        for obj in objs:
            if obj not in failed_objs:
                self.clear_profile_edit(obj)

        if failed_objs:
            self.show_error(context, "\n".join(errors))
            self.reenter_edit_mode(context, failed_objs)
            return False
        return True

    def plan_profile_edit(self, obj: bpy.types.Object) -> Union[tuple, None]:
        """See ``tool.Model.plan_profile_edit``. ``None`` if ``obj`` isn't a swept solid's profile."""
        item = tool.Geometry.get_active_representation(obj)
        assert isinstance(mesh := obj.data, bpy.types.Mesh)
        if not (item and item.is_a("IfcSweptAreaSolid")) or not mesh.vertices:
            return None
        co = np.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        handles = sorted(tool.Model.get_extrusion_handle_indices(obj))
        is_profile = np.ones(len(co), dtype=bool)
        is_profile[handles] = False
        handle_co = co[handles[0]] if handles else None
        is_locked = tool.Geometry.get_geometry_props().is_extrusion_direction_locked
        is_topology_changed = mesh.get("bbim_profile_topology") != tool.Model.get_profile_topology(obj)
        return tool.Model.plan_profile_edit(mesh, co[is_profile], handle_co, is_locked, is_topology_changed)

    def move_item_with_profile(self, obj: bpy.types.Object, offset: npt.NDArray[np.float64]) -> bool:
        """Move ``obj`` by ``offset`` in its own frame, keeping its mesh in place.

        Call ``tool.Geometry.sync_item_positions`` afterwards to write the item's Position.

        :return: ``True`` if it moved.
        """
        if not offset.any():
            return False
        assert isinstance(mesh := obj.data, bpy.types.Mesh)
        mesh.transform(Matrix.Translation(-Vector(offset)))
        obj.matrix_world = obj.matrix_world @ Matrix.Translation(Vector(offset))
        return True

    def edit_extrusion(self, obj: bpy.types.Object, extrusion: Union[npt.NDArray[np.float64], None]) -> bool:
        """Set an extrusion's depth and direction from its new extrusion vector, in metres in the item's frame.

        :return: ``True`` if the IFC changed.
        """
        if extrusion is None:
            return False
        ifc_file = tool.Ifc.get()
        item = tool.Geometry.get_active_representation(obj)
        assert item
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(ifc_file)
        length = float(np.linalg.norm(extrusion))
        item.Depth = length / unit_scale
        direction = extrusion / length
        old_direction = np.array(item.ExtrudedDirection.DirectionRatios, dtype=float)
        if not np.allclose(direction, old_direction / np.linalg.norm(old_direction), atol=1e-9):
            old_entity = item.ExtrudedDirection
            item.ExtrudedDirection = ifc_file.createIfcDirection(direction.tolist())
            ifcopenshell.util.element.remove_deep2(ifc_file, old_entity)
        return True

    def clear_profile_edit(self, obj: bpy.types.Object) -> None:
        """Remove what Tab in stored on a profile to compare against."""
        if isinstance(mesh := obj.data, bpy.types.Mesh):
            for key in ("bbim_profile_co", "bbim_profile_topology", "bbim_extrusion_vector", "bbim_extrusion_handle"):
                mesh.pop(key, None)
        for group in list(obj.vertex_groups):
            if tool.Model.EXTRUSION_HANDLE_GROUP in group.name:
                obj.vertex_groups.remove(group)

    def is_unchanged_item_edit(self, obj: bpy.types.Object) -> bool:
        """Compare against the checksum taken when the item entered edit mode.

        The checksum only covers vertices, edges and faces, so a profile's arc and circle markers are compared too:
        marking a 3-point arc moves no vertex.
        """
        assert isinstance(mesh := obj.data, bpy.types.Mesh)
        checksum = tool.Geometry.get_mesh_props(mesh).mesh_checksum
        if not checksum or checksum != tool.Geometry.get_mesh_checksum(mesh):
            return False
        topology = mesh.get("bbim_profile_topology")
        return topology is None or topology == tool.Model.get_profile_topology(obj)

    def validate_profile_edits(
        self, objs: list[bpy.types.Object], plans: dict[bpy.types.Object, tuple]
    ) -> Union[str, None]:
        """Check the edited profiles and curves without writing anything to the IFC.

        :param plans: ``plan_profile_edit`` of each swept solid's profile.
        :return: An error message, or ``None`` if every edit can be saved.
        """
        invalid: list[str] = []
        swept_areas: dict[int, str] = {}
        shared: list[str] = []
        flat: list[str] = []
        for obj in objs:
            item = tool.Geometry.get_active_representation(obj)
            assert item
            plan = plans.get(obj)
            if plan and plan[2] is not None and not tool.Model.is_valid_extrusion(obj.data, plan[2]):
                flat.append(obj.name)
            if plan and plan[1] != "RESHAPED":
                continue  # The profile itself isn't rewritten
            if item.is_a("IfcSweptAreaSolid"):
                result = tool.Model.auto_detect_profiles(obj, obj.data, Matrix())
                is_valid = isinstance(result, dict) and result["profile_def"]
                profile_id = item.SweptArea.id()
                if profile_id in swept_areas:
                    # Saving one would overwrite the other, as both replace the same profile
                    shared.append(f"{swept_areas[profile_id]} and {obj.name}")
                swept_areas[profile_id] = obj.name
            elif item.is_a("IfcAnnotationFillArea"):
                result = tool.Model.auto_detect_annotation_fill_area(obj, obj.data)
                is_valid = isinstance(result, dict) and result["annotation_fill_area"]
            elif tool.Geometry.is_curvelike_item(item):
                result = tool.Model.auto_detect_curves(obj, obj.data, Matrix())
                is_valid = isinstance(result, dict) and result["curves"]
            else:
                continue
            if not is_valid:
                invalid.append(obj.name)

        if invalid and not flat and len(objs) == 1:
            return "INVALID PROFILE"
        messages = []
        if invalid:
            messages.append(f"INVALID PROFILE: {', '.join(invalid)}")
        if shared:
            messages.append(f"These items share a profile, so edit them one at a time: {'; '.join(shared)}")
        if flat:
            messages.append(f"The extrusion handle can't reach or cross the profile: {', '.join(flat)}")
        return "\n".join(messages) or None

    def show_error(self, context: bpy.types.Context, error: str) -> None:
        if bpy.app.background:
            # A popup menu needs a real window
            self.report({"ERROR"}, error.replace("\n", ". "))
            return

        def msg(self, context):
            for line in error.split("\n"):
                self.layout.label(text=line)

        context.window_manager.popup_menu(msg, title="Error", icon="ERROR")

    def reenter_edit_mode(self, context: bpy.types.Context, objs: list[bpy.types.Object]) -> None:
        for obj in context.selected_objects:
            obj.select_set(False)
        for obj in objs:
            obj.select_set(True)
        context.view_layer.objects.active = objs[0]
        profile_objs = []
        for obj in objs:
            item = tool.Geometry.get_active_representation(obj)
            if item and not tool.Geometry.is_meshlike_item(item):
                profile_objs.append(obj)
        if profile_objs:
            ProfileDecorator.install(context, objects=profile_objs if len(objs) > 1 else None)
        self.enable_edit_mode(context)

    def edit_representation_item(self, obj: bpy.types.Object, reload: bool = True) -> Union[str, None]:
        """Save one edited item.

        :param reload: Reload the representation object afterwards.
        :return: An error message if the item couldn't be saved, else ``None``.
        """
        props = tool.Geometry.get_geometry_props()
        item = tool.Geometry.get_active_representation(obj)
        assert item

        # Fix vertex order for annotation items
        rep_obj = props.representation_obj
        if rep_obj:
            element = tool.Ifc.get_entity(rep_obj)
            if element and self._is_annotation_object(element):
                tool.Geometry.ensure_annotation_vertex_order(obj)

        if tool.Geometry.is_meshlike_item(item):
            if tool.Geometry.is_geometric_data(obj.data) and (
                item.is_a("IfcVertex") or item.is_a("IfcEdge") or obj.data.polygons
            ):
                try:
                    tool.Geometry.edit_meshlike_item(obj, reload=reload)
                except ValueError as e:
                    # A face that is no longer one planar face, for example
                    return str(e)
            else:
                tool.Geometry.import_item(obj)
        elif item.is_a("IfcSweptAreaSolid"):
            ProfileDecorator.uninstall()
            if not (profile := tool.Model.export_profile(obj)):
                return "INVALID PROFILE"

            old_profile = item.SweptArea
            profile.ProfileName = old_profile.ProfileName
            for inverse in tool.Ifc.get().get_inverse(old_profile):
                ifcopenshell.util.element.replace_attribute(inverse, old_profile, profile)
            tool.Profile.replace_profile_in_profiles_ui(old_profile.id(), profile.id())
            ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), old_profile)

            if reload:
                tool.Geometry.reload_representation(props.representation_obj)
            tool.Geometry.import_item(obj)
            tool.Geometry.import_item_attributes(obj)

            element = tool.Ifc.get_entity(props.representation_obj)
            # Only certain classes should have a footprint
            if element.is_a() in ("IfcSlab", "IfcRamp"):
                footprint_context = ifcopenshell.util.representation.get_context(
                    tool.Ifc.get(), "Plan", "FootPrint", "SKETCH_VIEW"
                )
                if footprint_context:
                    if profile.is_a("IfcCompositeProfileDef"):
                        profiles = profile.Profiles
                    else:
                        profiles = [profile]
                    curves = []
                    for profile in profiles:
                        curves.append(profile.OuterCurve)
                        if profile.is_a("IfcArbitraryProfileDefWithVoids"):
                            curves.extend(profile.InnerCurves)
                    new_footprint = ifcopenshell.api.geometry.add_footprint_representation(
                        tool.Ifc.get(),
                        context=footprint_context,
                        curves=curves,
                    )
                    old_footprint = ifcopenshell.util.representation.get_representation(
                        element, "Plan", "FootPrint", "SKETCH_VIEW"
                    )
                    if old_footprint:
                        for inverse in tool.Ifc.get().get_inverse(old_footprint):
                            ifcopenshell.util.element.replace_attribute(inverse, old_footprint, new_footprint)
                        bonsai.core.geometry.remove_representation(
                            tool.Ifc, tool.Geometry, obj=obj, representation=old_footprint
                        )
                    else:
                        ifcopenshell.api.geometry.assign_representation(
                            tool.Ifc.get(),
                            product=element,
                            representation=new_footprint,
                        )
        elif item.is_a("IfcAnnotationFillArea"):
            ProfileDecorator.uninstall()
            if not (profile := tool.Model.export_annotation_fill_area(obj)):
                return "INVALID PROFILE"

            for inverse in tool.Ifc.get().get_inverse(item):
                ifcopenshell.util.element.replace_attribute(inverse, item, profile)
            ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), item)
            tool.Ifc.link(profile, obj.data)

            if reload:
                tool.Geometry.reload_representation(props.representation_obj)
            tool.Geometry.import_item(obj)
            tool.Geometry.import_item_attributes(obj)
        elif tool.Geometry.is_curvelike_item(item):
            ProfileDecorator.uninstall()
            new = tool.Model.export_curves(obj)

            if not new:
                return "INVALID PROFILE"

            additional_curves = []
            if len(new) > 1:
                additional_curves = new[1:]
            new = new[0]

            for inverse in tool.Ifc.get().get_inverse(item):
                ifcopenshell.util.element.replace_attribute(inverse, item, new)
            ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), item)

            tool.Ifc.link(new, obj.data)
            tool.Geometry.import_item(obj)

            for item in additional_curves:
                representation = tool.Geometry.get_active_representation(props.representation_obj)
                representation = ifcopenshell.util.representation.resolve_representation(representation)
                representation.Items = list(representation.Items) + [item]

                mesh = bpy.data.meshes.new("temp")
                new_obj = bpy.data.objects.new("temp", mesh)
                tool.Geometry.name_item_object(new_obj, item)
                tool.Ifc.link(item, mesh)
                bpy.context.collection.objects.link(new_obj)
                props.add_item_object(new_obj, item)
                new_obj.matrix_world = obj.matrix_world
                tool.Geometry.import_item(new_obj)

            if additional_curves:
                tool.Root.reload_item_decorator()
            if reload:
                tool.Geometry.reload_representation(props.representation_obj)

    def enable_edit_mode(self, context):
        if tool.Blender.toggle_edit_mode(context) == {"CANCELLED"}:
            return {"CANCELLED"}
        props = tool.Geometry.get_geometry_props()
        props.is_changing_mode = True
        if props.mode != "EDIT":
            props.mode = "EDIT"
        props.is_changing_mode = False

    def _is_annotation_object(self, element: ifcopenshell.entity_instance) -> bool:
        """Check if element is an annotation object that needs vertex order preservation."""
        if not element.is_a("IfcAnnotation"):
            return False

        # Object types that have semantic vertex order (arrow direction, text position)
        annotation_types_with_order = {
            "TEXT_LEADER",
            "DIMENSION",
            "RADIUS",
            "DIAMETER",
            "ANGLE",
            "FALL",
            "SLOPE_ANGLE",
            "SLOPE_FRACTION",
            "SLOPE_PERCENT",
            "STAIR_ARROW",
            "PLAN_LEVEL",
            "SECTION_LEVEL",
            "SECTION",
            "ELEVATION",
        }

        return element.ObjectType in annotation_types_with_order


class DirectProfileEdit(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.direct_profile_edit"
    bl_label = "IFC Direct Profile Edit"
    bl_description = "Directly enter profile/axis edit mode, or exit back to object mode"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Only allow in OBJECT or EDIT modes
        if context.mode not in ("OBJECT", "EDIT_MESH", "EDIT_CURVE"):
            return False

        # Must have an active object
        if not context.active_object:
            return False

        # In edit mode, we're good to go (we'll exit)
        if context.mode in ("EDIT_MESH", "EDIT_CURVE"):
            return True

        # In object mode, check if it's an editable object type
        obj = context.active_object

        # Only mesh and curve objects are editable
        if obj.type not in ("MESH", "CURVE"):
            return False

        return True

    def _execute(self, context):
        # Ensure we're only working with the active object
        # Deselect all other objects if multiple are selected
        active_obj = context.active_object
        if active_obj and context.mode == "OBJECT":
            if len(context.selected_objects) > 1:
                self.report(
                    {"WARNING"},
                    "Currently Direct Profile Edit only works on one object at a time. Operating on active object only.",
                )
                bpy.ops.object.select_all(action="DESELECT")
                active_obj.select_set(True)
                context.view_layer.objects.active = active_obj

        # If we're already in edit mode, exit to object mode and SAVE changes
        if context.mode in ("EDIT_MESH", "EDIT_CURVE"):
            return self.handle_exit_edit_mode(context)

        # We're in object mode, try to enter profile/axis edit
        return self.handle_enter_edit_mode(context)

    def handle_exit_edit_mode(self, context):
        """Handle exiting from edit mode and saving changes."""
        obj = context.active_object
        if not obj:
            return {"CANCELLED"}

        # Check if we're editing a representation item
        if tool.Geometry.is_representation_item(obj):
            return self.exit_item_edit_mode(context, obj)

        # Check if we're editing an element-level profile or axis
        element = tool.Ifc.get_entity(obj)
        if element and tool.Geometry.has_mesh_properties(obj.data):
            return self.exit_element_edit_mode(context, obj, element)

        # For other edit modes, use standard operator
        return bpy.ops.bim.override_mode_set_object()

    def exit_item_edit_mode(self, context, obj):
        """Exit from representation item editing."""
        try:
            # Make absolutely sure we're in object mode before proceeding
            if context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT", toggle=False)

            item = tool.Geometry.get_active_representation(obj)
            if not item:
                return bpy.ops.bim.override_mode_set_object()

            # Fix vertex order for annotation items
            props = tool.Geometry.get_geometry_props()
            rep_obj = props.representation_obj
            if rep_obj:
                element = tool.Ifc.get_entity(rep_obj)
                if element and OverrideModeSetObject._is_annotation_object(self, element):
                    tool.Geometry.ensure_annotation_vertex_order(obj)

            # Handle SweptAreaSolid
            if item.is_a("IfcSweptAreaSolid"):
                from bonsai.bim.module.model.decorator import ProfileDecorator

                ProfileDecorator.uninstall()

                profile = tool.Model.export_profile(obj)
                if not profile:

                    def msg(self, context):
                        self.layout.label(text="INVALID PROFILE")

                    context.window_manager.popup_menu(msg, title="Error", icon="ERROR")
                    tool.Blender.toggle_edit_mode(context)
                    ProfileDecorator.install(context)
                    return {"CANCELLED"}

                old_profile = item.SweptArea
                profile.ProfileName = old_profile.ProfileName

                ifc_file = tool.Ifc.get()
                for inverse in ifc_file.get_inverse(old_profile):
                    ifcopenshell.util.element.replace_attribute(inverse, old_profile, profile)

                tool.Profile.replace_profile_in_profiles_ui(old_profile.id(), profile.id())
                ifcopenshell.util.element.remove_deep2(ifc_file, old_profile)

                if props.representation_obj:
                    tool.Geometry.reload_representation(props.representation_obj)
                    tool.Geometry.disable_item_mode()

                return {"FINISHED"}

            # Handle curvelike items (annotations)
            elif tool.Geometry.is_curvelike_item(item):
                from bonsai.bim.module.model.decorator import ProfileDecorator

                ProfileDecorator.uninstall()

                new = tool.Model.export_curves(obj)

                if not new:

                    def msg(self, context):
                        self.layout.label(text="INVALID PROFILE")

                    context.window_manager.popup_menu(msg, title="Error", icon="ERROR")
                    tool.Blender.toggle_edit_mode(context)
                    ProfileDecorator.install(context)
                    return {"CANCELLED"}

                additional_curves = []
                if len(new) > 1:
                    additional_curves = new[1:]
                new = new[0]

                ifc_file = tool.Ifc.get()
                for inverse in ifc_file.get_inverse(item):
                    ifcopenshell.util.element.replace_attribute(inverse, item, new)
                ifcopenshell.util.element.remove_deep2(ifc_file, item)

                tool.Ifc.link(new, obj.data)
                tool.Geometry.import_item(obj)

                for curve_item in additional_curves:
                    representation = tool.Geometry.get_active_representation(props.representation_obj)
                    representation = ifcopenshell.util.representation.resolve_representation(representation)
                    representation.Items = list(representation.Items) + [curve_item]

                    mesh = bpy.data.meshes.new("temp")
                    new_obj = bpy.data.objects.new("temp", mesh)
                    tool.Geometry.name_item_object(new_obj, curve_item)
                    tool.Ifc.link(curve_item, mesh)
                    bpy.context.collection.objects.link(new_obj)
                    props.add_item_object(new_obj, curve_item)
                    new_obj.matrix_world = obj.matrix_world
                    tool.Geometry.import_item(new_obj)

                if additional_curves:
                    tool.Root.reload_item_decorator()

                # Reload representation and exit item mode
                tool.Geometry.reload_representation(props.representation_obj)
                tool.Geometry.disable_item_mode()

                return {"FINISHED"}

            # Handle meshlike items
            elif tool.Geometry.is_meshlike_item(item):
                if tool.Geometry.is_geometric_data(obj.data) and (
                    item.is_a("IfcVertex") or item.is_a("IfcEdge") or obj.data.polygons
                ):
                    tool.Geometry.edit_meshlike_item(obj)
                else:
                    tool.Geometry.import_item(obj)
                tool.Root.reload_item_decorator()

                # Exit item mode to return to object mode
                tool.Geometry.disable_item_mode()

                return {"FINISHED"}

            # Fallback
            else:
                return bpy.ops.bim.override_mode_set_object()

        except Exception as e:
            self.report({"ERROR"}, f"Failed to save item changes: {str(e)}")
            return {"CANCELLED"}

    def exit_element_edit_mode(self, context, obj, element):
        """Exit from element-level profile or axis editing."""
        try:
            mesh_props = tool.Geometry.get_mesh_props(obj.data)

            # Check if we're editing axis
            if mesh_props.subshape_type == "AXIS":
                return bpy.ops.bim.edit_extrusion_axis()

            # Otherwise, we're editing a profile
            body = ifcopenshell.util.representation.get_representation(element, "Model", "Body", "MODEL_VIEW")
            if body:
                body = ifcopenshell.util.representation.resolve_representation(body)
                extrusion = tool.Model.get_extrusion(body)
                if extrusion:
                    return bpy.ops.bim.edit_extrusion_profile()
        except Exception as e:
            self.report({"ERROR"}, f"Failed to save profile/axis changes: {str(e)}")
            return {"CANCELLED"}

        # Fallback to standard operator
        return bpy.ops.bim.override_mode_set_object()

    def handle_enter_edit_mode(self, context):
        """Handle entering edit mode from object mode."""
        obj = context.active_object
        if not obj:
            return {"CANCELLED"}

        # Check if object has mesh or curve data
        if not hasattr(obj, "data") or not obj.data:
            self.report({"INFO"}, "Object has no editable data")
            return {"CANCELLED"}

        element = tool.Ifc.get_entity(obj)
        if not element:
            self.report({"INFO"}, "Active object is not an IFC element")
            return {"CANCELLED"}

        # Check if this is a LAYER2 element (wall, railing, etc.)
        try:
            material_usage = tool.Model.get_usage_type(element)
        except:
            material_usage = None

        if material_usage == "LAYER2":
            self.report({"ERROR"}, "LAYER2 elements (walls, railings, etc.) cannot use profile editing.")
            return {"CANCELLED"}

        # Try to get representation
        try:
            representation = tool.Geometry.get_active_representation(obj)
        except:
            representation = None

        if not representation:
            self.report({"INFO"}, "Object has no active representation")
            return {"CANCELLED"}

        # Check for PROFILE usage (beams, columns, members) - should edit axis
        if material_usage == "PROFILE":
            try:
                return bpy.ops.bim.enable_editing_extrusion_axis()
            except Exception as e:
                self.report({"ERROR"}, f"Failed to enable axis editing: {str(e)}")
                return {"CANCELLED"}

        # Check if this is an element with an extrusion profile (LAYER3, etc)
        try:
            body = ifcopenshell.util.representation.get_representation(element, "Model", "Body", "MODEL_VIEW")
            if body:
                body = ifcopenshell.util.representation.resolve_representation(body)
                extrusion = tool.Model.get_extrusion(body)
                if extrusion and not tool.Geometry.is_representation_item(obj):
                    return bpy.ops.bim.enable_editing_extrusion_profile()
        except Exception as e:
            self.report({"ERROR"}, f"Failed to enable profile editing: {str(e)}")
            return {"CANCELLED"}

        # Otherwise, try to enter item mode and edit SweptAreaSolid
        return self.enter_item_edit_mode(context, obj)

    def enter_item_edit_mode(self, context, obj):
        """Enter item mode for representation item editing."""
        try:
            props = tool.Geometry.get_geometry_props()
            if not props.representation_obj:
                bpy.ops.bim.import_representation_items()
                props = tool.Geometry.get_geometry_props()

            # Find an editable item - prioritize SweptAreaSolid but allow others
            editable_item_obj = None
            swept_solid_obj = None

            for item_obj_data in props.item_objs:
                item_obj = item_obj_data.obj
                if not item_obj:
                    continue
                try:
                    item = tool.Geometry.get_active_representation(item_obj)
                    if not item:
                        continue

                    # Prioritize SweptAreaSolid
                    if item.is_a("IfcSweptAreaSolid"):
                        swept_solid_obj = item_obj
                        editable_item_obj = item_obj
                        break

                    # But accept other editable types as fallback
                    if not editable_item_obj:
                        editable_item_obj = item_obj
                except:
                    continue

            if not editable_item_obj:
                self.report({"INFO"}, "No editable representation item found")
                tool.Geometry.disable_item_mode()
                return {"CANCELLED"}

            # Select and activate the editable object
            bpy.ops.object.select_all(action="DESELECT")
            editable_item_obj.select_set(True)
            context.view_layer.objects.active = editable_item_obj

            # Get the item to determine how to edit it
            item = tool.Geometry.get_active_representation(editable_item_obj)

            # Handle SweptAreaSolid with profile import
            if item.is_a("IfcSweptAreaSolid"):
                profile = item.SweptArea
                res = tool.Model.import_profile(profile, obj=editable_item_obj)
                if res is None:
                    self.report({"ERROR"}, "Couldn't import profile for editing")
                    tool.Geometry.disable_item_mode()
                    return {"CANCELLED"}

                tool.Ifc.link(item, editable_item_obj.data)
                tool.Blender.toggle_edit_mode(context)

                from bonsai.bim.module.model.decorator import ProfileDecorator

                ProfileDecorator.install(context)

                if not bpy.app.background:
                    tool.Blender.set_viewport_tool("bim.cad_tool")

                return {"FINISHED"}

            # Handle other item types (annotations, curves, etc.)
            elif tool.Geometry.is_curvelike_item(item):
                tool.Model.import_curve(item, obj=editable_item_obj)
                tool.Ifc.link(item, editable_item_obj.data)
                tool.Blender.toggle_edit_mode(context)

                from bonsai.bim.module.model.decorator import ProfileDecorator

                ProfileDecorator.install(context)

                if not bpy.app.background:
                    tool.Blender.set_viewport_tool("bim.cad_tool")

                return {"FINISHED"}

            # Handle meshlike items
            elif tool.Geometry.is_meshlike_item(item):
                tool.Geometry.dissolve_triangulated_edges(editable_item_obj)
                tool.Blender.select_and_activate_single_object(context, editable_item_obj)
                assert isinstance(mesh := editable_item_obj.data, bpy.types.Mesh)
                props = tool.Geometry.get_mesh_props(mesh)
                props.mesh_checksum = tool.Geometry.get_mesh_checksum(mesh)
                tool.Blender.toggle_edit_mode(context)
                return {"FINISHED"}

            else:
                self.report({"INFO"}, f"Editing {item.is_a()} geometry is not yet supported")
                tool.Geometry.disable_item_mode()
                return {"CANCELLED"}

        except Exception as e:
            self.report({"ERROR"}, f"Failed to enter item edit mode: {str(e)}")
            try:
                tool.Geometry.disable_item_mode()
            except:
                pass
            return {"CANCELLED"}


class FlipObject(bpy.types.Operator):
    bl_idname = "bim.flip_object"
    bl_label = "Flip Object"
    bl_description = "Flip Element about its local axes, keep the position"
    bl_options = {"REGISTER", "UNDO"}

    flip_local_axes: bpy.props.EnumProperty(
        name="Flip Local Axes", items=(("XY", "XY", ""), ("YZ", "YZ", ""), ("XZ", "XZ", "")), default="XY"
    )

    def execute(self, context):
        for obj in context.selected_objects:
            tool.Geometry.flip_object(obj, self.flip_local_axes)
        return {"FINISHED"}


class EnableEditingRepresentationItems(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.enable_editing_representation_items"
    bl_label = "Enable Editing Representation Items"
    bl_description = "Enable editing representation items for all selected objects, and enter item mode"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        objs = tool.Geometry.get_selected_objects_with_representations()
        props = tool.Geometry.get_geometry_props()
        obj = context.active_object
        if context.mode == "OBJECT" and not props.representation_obj and obj and obj.data and tool.Ifc.get_entity(obj):
            bpy.ops.bim.import_representation_items()  # The same as the item mode switch
        if props.representation_obj:
            objs.add(props.representation_obj)
        for obj in objs:
            tool.Geometry.enable_editing_representation_items(obj)


class DisableEditingRepresentationItems(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.disable_editing_representation_items"
    bl_label = "Disable Editing Representation Items"
    bl_description = "Disable editing representation items for all selected objects, and leave item mode"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        objs = tool.Geometry.get_selected_objects_with_representations()
        props = tool.Geometry.get_geometry_props()
        if props.representation_obj:
            objs.add(props.representation_obj)
        for obj in objs:
            tool.Geometry.disable_editing_representation_items(obj)
        if props.representation_obj and props.mode != "OBJECT":
            props.mode = "OBJECT"  # Its update leaves item mode, the same as the mode switch


class JoinRepresentationItems(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.join_representation_items"
    bl_label = "Join Items"
    bl_description = (
        "Join the selected mesh items, or extrusions, into the active one (in vertex mode, the edited items with "
        "something selected, after saving the edits). The joined item keeps the active item's style, and an "
        "extrusion its depth and profile plane. Extrusions must have the same direction, with profiles that "
        "don't overlap"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        if not tool.Geometry.get_geometry_props().representation_obj:
            cls.poll_message_set("Only in item mode")
            return False
        return True

    def _execute(self, context):
        is_editing = context.mode == "EDIT_MESH"
        objs = context.objects_in_mode if is_editing else context.selected_objects
        objs = [o for o in objs if tool.Geometry.is_representation_item(o)]
        if is_editing:
            # Of the edited items, those with something selected, else all of them
            objs = [o for o in objs if self.has_selected_vertices(o)] or objs
        active = context.active_object
        target = active if active in objs else (objs[0] if objs else None)
        items = {o.name: tool.Geometry.get_active_representation(o) for o in objs}
        meshes = [name for name, item in items.items() if item and tool.Geometry.is_separable_item(item)]
        profiles = [name for name, item in items.items() if item and tool.Geometry.is_separable_profile_item(item)]
        names = meshes if target and target.name in meshes else profiles
        if len(names) < 2 or not target or target.name not in names:
            self.report(
                {"ERROR"},
                "Select two or more mesh items (tessellations or faceted breps), or two or more extrusions, to join",
            )
            return {"CANCELLED"}
        target_name = target.name

        if is_editing:
            bpy.ops.bim.override_mode_set_object("INVOKE_DEFAULT")
            if context.mode == "EDIT_MESH":
                return {"CANCELLED"}  # An edit couldn't be saved, and its error was shown

        objs = [obj for name in names if (obj := bpy.data.objects.get(name))]
        target = bpy.data.objects[target_name]
        if names is profiles:
            target_item = tool.Geometry.get_active_representation(target)
            others = [o for o in objs if o != target]
            other_items = [tool.Geometry.get_active_representation(o) for o in others]
            if error := tool.Geometry.join_profile_items(target_item, other_items):
                self.report({"ERROR"}, error)
                return {"CANCELLED"}
            for obj in others:
                tool.Geometry.delete_ifc_item(obj)
            tool.Geometry.import_item(target)
            tool.Geometry.reload_representation(tool.Geometry.get_geometry_props().representation_obj)
            tool.Root.reload_item_decorator()
            tool.Blender.set_objects_selection(context, target, [target], clear_previous_selection=True)
        else:
            tool.Blender.set_objects_selection(context, target, objs, clear_previous_selection=True)
            bpy.ops.bim.override_object_join()
        rep_obj = tool.Geometry.get_geometry_props().representation_obj
        if rep_obj and tool.Geometry.get_object_geometry_props(rep_obj).is_editing:
            tool.Geometry.enable_editing_representation_items(rep_obj)

    def has_selected_vertices(self, obj: bpy.types.Object) -> bool:
        """Whether an item in edit mode has a selected vertex, not counting an extrusion's handle."""
        obj.update_from_editmode()
        assert isinstance(mesh := obj.data, bpy.types.Mesh)
        handles = tool.Model.get_extrusion_handle_indices(obj)
        return any(v.select and v.index not in handles for v in mesh.vertices)


class RemoveRepresentationItem(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.remove_representation_item"
    bl_label = "Remove Representation Item"
    bl_options = {"REGISTER", "UNDO"}
    representation_item_id: bpy.props.IntProperty()

    @classmethod
    def poll(cls, context):
        if tool.Geometry.get_geometry_props().representation_obj:
            return False  # Artificial restriction for now to prevent removing when in item mode
        if (
            not (obj := tool.Geometry.get_active_or_representation_obj())
            or len(tool.Geometry.get_object_geometry_props(obj).items) <= 1
        ):
            cls.poll_message_set(
                "Active object need to have more than 1 representation items to keep representation valid"
            )
            return False
        return True

    def _execute(self, context):
        assert (obj := tool.Geometry.get_active_or_representation_obj())
        assert (element := tool.Ifc.get_entity(obj))
        ifc_file = tool.Ifc.get()

        representation_item = ifc_file.by_id(self.representation_item_id)
        tool.Geometry.remove_representation_item(representation_item, element)
        tool.Geometry.reload_representation(obj)


class SelectRepresentationItem(bpy.types.Operator):
    bl_idname = "bim.select_representation_item"
    bl_label = "Select Representation Item"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        props = tool.Geometry.get_geometry_props()
        if not props.representation_obj:
            cls.poll_message_set("No object opened in item mode.")
            return False
        return True

    def execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        obj_props = tool.Geometry.get_object_geometry_props(obj)
        assert obj_props.active_item
        item = tool.Ifc.get().by_id(obj_props.active_item.ifc_definition_id)
        item_ids = self.get_nested_item_ids(item)

        props = tool.Geometry.get_geometry_props()
        for item_obj in props.item_objs:
            obj_ = item_obj.obj
            props = tool.Geometry.get_mesh_props(obj_.data)
            if props.ifc_definition_id in item_ids:
                tool.Blender.select_object(obj_)
        return {"FINISHED"}

    def get_nested_item_ids(self, item):
        results = set()
        if item.is_a("IfcBooleanResult"):
            results.update(self.get_nested_item_ids(item.FirstOperand))
            results.update(self.get_nested_item_ids(item.SecondOperand))
        elif item.is_a("IfcCsgSolid"):
            results.update(self.get_nested_item_ids(item.TreeRootExpression))
        else:
            results.add(item.id())
        return results


class ClickRepresentationItem(bpy.types.Operator):
    bl_idname = "bim.click_representation_item"
    bl_label = "Select Representation Item"
    bl_description = (
        "Select this item's geometry, in item mode or edit mode, and make it the active one, keeping the other "
        "selected items.\n\n"
        "Ctrl+Click, or click its checkbox, to add it to or remove it from the selection"
    )
    bl_options = {"REGISTER", "UNDO"}
    index: bpy.props.IntProperty()
    extend: bpy.props.BoolProperty(name="Extend", default=False, options={"SKIP_SAVE"})
    toggle: bpy.props.BoolProperty(
        name="Toggle", description="Always add or remove, as Ctrl+Click does", default=False, options={"SKIP_SAVE"}
    )
    tooltip: bpy.props.StringProperty(name="Tooltip", options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, properties):
        # Representation items have no name, so each row says which item it is here
        return f"{properties.tooltip}\n\n{cls.bl_description}" if properties.tooltip else cls.bl_description

    def invoke(self, context, event):
        self.extend = event.ctrl
        return self.execute(context)

    def execute(self, context):
        if not (obj := tool.Geometry.get_active_or_representation_obj()):
            return {"CANCELLED"}
        props = tool.Geometry.get_object_geometry_props(obj)
        if not 0 <= self.index < len(props.items):
            return {"CANCELLED"}
        item_id = props.items[self.index].ifc_definition_id
        # The raw value, so its update callback doesn't select the item on its own
        props["active_item_index"] = self.index
        if self.extend or self.toggle:
            is_selected = item_id in tool.Geometry.get_selected_representation_items(props)
            tool.Geometry.select_representation_items_in_scene(props, [item_id], state=not is_selected, extend=True)
        else:
            # Added to the selection, so clicking through the rows doesn't lose the items checked so far
            tool.Geometry.select_representation_items_in_scene(props, [item_id], extend=True)
        return {"FINISHED"}


def poll_editing_representation_item_style(cls, context):
    if not (obj := tool.Geometry.get_active_or_representation_obj()):
        return False
    props = tool.Geometry.get_object_geometry_props(obj)
    if not props.is_editing:
        return False
    if not (item := props.active_item):
        return False
    shape_aspect = item.shape_aspect
    if shape_aspect == "":
        return True

    from bonsai.bim.module.material.data import ObjectMaterialData

    if not ObjectMaterialData.is_loaded:
        ObjectMaterialData.load()
    constituents = ObjectMaterialData.data["active_material_constituents"]
    if any(c for c in constituents if c == shape_aspect):
        cls.poll_message_set(
            "Style comes from item's shape aspect related to the material constituent "
            "with the same name and cannot be edited on representation item directly - "
            "you can change it from the material constituent"
        )
        return False
    return True


class EnableEditingRepresentationItemStyle(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.enable_editing_representation_item_style"
    bl_label = "Enable Editing Representation Item Style"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return poll_editing_representation_item_style(cls, context)

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        props.is_editing_item_style = True
        ifc_file = tool.Ifc.get()

        # set dropdown to currently active style
        assert (active_item := props.active_item)
        representation_item_id = active_item.ifc_definition_id
        representation_item = ifc_file.by_id(representation_item_id)
        style = tool.Style.get_representation_item_style(representation_item)
        if style:
            props.representation_item_style = str(style.id())


class EditRepresentationItemStyle(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.edit_representation_item_style"
    bl_label = "Edit Representation Item Style"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        props.is_editing_item_style = False
        ifc_file = tool.Ifc.get()

        surface_style_id = tool.Blender.get_enum_safe(props, "representation_item_style")
        if surface_style_id in (None, "-"):
            surface_style = None
        else:
            surface_style = ifc_file.by_id(int(props.representation_item_style))

        # Every item selected in the viewport (checked in the list), or else the active one
        item_ids = tool.Geometry.get_selected_representation_items(props)
        if not item_ids:
            assert (active_item := props.active_item)
            item_ids = {active_item.ifc_definition_id}

        from bonsai.bim.module.material.data import ObjectMaterialData

        if not ObjectMaterialData.is_loaded:
            ObjectMaterialData.load()
        constituents = set(ObjectMaterialData.data["active_material_constituents"])
        skipped: list[str] = []
        restyled: set[int] = set()
        for ui_item in props.items:
            if ui_item.ifc_definition_id not in item_ids:
                continue
            if ui_item.shape_aspect and ui_item.shape_aspect in constituents:
                # As in poll_editing_representation_item_style, its material constituent gives its style
                skipped.append(f"{ui_item.shape_aspect} {ui_item.name}")
                continue
            item = ifc_file.by_id(ui_item.ifc_definition_id)
            tool.Style.assign_style_to_representation_item(item, surface_style)
            restyled.update(tool.Geometry.get_nested_item_ids(item))
        tool.Geometry.reload_representation(obj)

        # In item mode (not edit mode), show the new style on the item objects too
        tool.Geometry.reimport_item_objects(restyled)

        # Show the new style names in the list now, without relying on its listener, which an add-on reload drops.
        # This also subscribes it again.
        if props.is_editing:
            tool.Geometry.enable_editing_representation_items(obj)
        if skipped:
            self.report({"INFO"}, f"Style comes from the material constituent, not changed: {', '.join(skipped)}")


class DisableEditingRepresentationItemStyle(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.disable_editing_representation_item_style"
    bl_label = "Disable Editing Representation Item Style"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        props = tool.Geometry.get_object_geometry_props(obj)
        props.is_editing_item_style = False


class UnassignRepresentationItemStyle(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.unassign_representation_item_style"
    bl_label = "Unassign Representation Item Style"
    bl_description = "Will remove the style from all selected objects"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return poll_editing_representation_item_style(cls, context)

    def _execute(self, context):
        active_obj = tool.Geometry.get_active_or_representation_obj()
        assert active_obj
        active_props = tool.Geometry.get_object_geometry_props(active_obj)
        active_props.is_editing_item_style = False

        # Get active representation item
        active_representation_item_id = active_props.active_item.ifc_definition_id
        active_representation_item = tool.Ifc.get_entity_by_id(active_representation_item_id)
        if not active_representation_item:
            self.report({"ERROR"}, f"Couldn't find representation item by id {active_representation_item_id}.")
            return {"CANCELLED"}

        # Retrieve styles applied to the active representation item
        active_styles = set()
        if hasattr(active_representation_item, "StyledByItem"):
            for styled_by_item in active_representation_item.StyledByItem:
                if hasattr(styled_by_item, "Styles"):
                    active_styles.update(styled_by_item.Styles)

        if not active_styles:
            self.report({"ERROR"}, "Couldn't find any styles associated with the active representation item.")
            return {"CANCELLED"}

        # Unassign matching styles from the active object itself
        for style in active_styles:
            tool.Style.assign_style_to_representation_item(active_representation_item, None)
            tool.Geometry.reload_representation(active_obj)
            break  # No need to check further if one matching style is found

        # Iterate over selected objects and unassign matching styles
        for obj in context.selected_objects:
            if obj == active_obj:
                continue  # Skip the active object itself

            # Get the IFC entity directly from the object
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue  # Skip if no IFC entity is found

            representation_item_id = element.Representation.Representations[0].Items[0].id()
            representation_item = tool.Ifc.get_entity_by_id(representation_item_id)

            if representation_item:
                # Retrieve styles for the current representation item
                styles = set()
                if hasattr(representation_item, "StyledByItem"):
                    for styled_by_item in representation_item.StyledByItem:
                        if hasattr(styled_by_item, "Styles"):
                            styles.update(styled_by_item.Styles)

                # Unassign matching styles
                for style in styles:
                    if style in active_styles:
                        tool.Style.assign_style_to_representation_item(representation_item, None)
                        tool.Geometry.reload_representation(obj)
                        break  # No need to check further if one matching style is found


class EnableEditingRepresentationItemShapeAspect(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.enable_editing_representation_item_shape_aspect"
    bl_label = "Enable Editing Representation Item Shape Aspect"
    bl_options = {"REGISTER", "UNDO"}
    adding: bpy.props.BoolProperty(
        name="Adding", description="Open the form for a new material constituent", default=False, options={"SKIP_SAVE"}
    )

    @classmethod
    def description(cls, context, properties):
        if properties.adding:
            return (
                "Add a material constituent and make the selected items out of it. A single material for the whole "
                "element becomes a constituent set, with that material as a constituent for the other items"
            )
        return "Choose the material constituent the selected items are made of, or another shape aspect"

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        props.is_editing_item_shape_aspect = True
        props.is_adding_constituent = self.adding
        props.new_constituent_name = ""

        # set dropdown to currently active shape aspect
        shape_aspect_id = props.active_item.shape_aspect_id
        if shape_aspect_id != 0:
            props.representation_item_shape_aspect = str(shape_aspect_id)

        # Set the material dropdown to the item's constituent, or to "other" for a shape aspect not named after one
        element = tool.Ifc.get_entity(obj)
        item = tool.Ifc.get_entity_by_id(props.active_item.ifc_definition_id)
        if element and item and (constituent := tool.Geometry.get_item_constituent(element, item)):
            props.representation_item_constituent = str(constituent.id())
        elif shape_aspect_id:
            props.representation_item_constituent = "OTHER"


class EditRepresentationItemShapeAspect(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.edit_representation_item_shape_aspect"
    bl_label = "Edit Representation Item Shape Aspect"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        element = tool.Ifc.get_entity(obj)
        assert element
        props = tool.Geometry.get_object_geometry_props(obj)
        props.is_editing_item_shape_aspect = False
        ifc_file = tool.Ifc.get()

        assert props.active_item
        representation_item_id = props.active_item.ifc_definition_id
        representation_item = ifc_file.by_id(representation_item_id)

        if props.representation_item_shape_aspect == "NEW":
            # Where the item's representation belongs: for an occurrence mapped from its type, the type's map,
            # not the occurrence's own representation
            base_representation = tool.Geometry.get_item_base_representation(representation_item)
            assert base_representation
            product_shape = tool.Geometry.get_representation_product_shape(base_representation)
            previous_shape_aspect_id = props.active_item.shape_aspect_id
            # will be None if item didn't had a shape aspect
            previous_shape_aspect = tool.Ifc.get_entity_by_id(previous_shape_aspect_id)
            assert product_shape is not None
            shape_aspect = tool.Geometry.create_shape_aspect(
                product_shape, base_representation, [representation_item], previous_shape_aspect
            )
        else:
            shape_aspect = ifc_file.by_id(int(props.representation_item_shape_aspect))
            tool.Geometry.add_representation_item_to_shape_aspect([representation_item], shape_aspect)

        # set attributes from UI
        shape_aspect_attrs = props.shape_aspect_attrs
        shape_aspect.Name = shape_aspect_attrs.name.strip() or "Unnamed"
        shape_aspect.Description = shape_aspect_attrs.description

        shape_aspect_representation = tool.Geometry.get_shape_aspect_representation_for_item(
            shape_aspect, representation_item
        )
        assert shape_aspect_representation
        styles = tool.Geometry.get_shape_aspect_styles(element, shape_aspect, representation_item)
        # TODO this looks wrong to me. In theory styles can be > 1 (e.g. curve
        # styles) and then the usecase will assign the wrong style.
        ifcopenshell.api.style.assign_representation_styles(
            ifc_file,
            shape_representation=shape_aspect_representation,
            styles=styles,
        )
        tool.Geometry.reload_representation(obj)


class DisableEditingRepresentationItemShapeAspect(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.disable_editing_representation_item_shape_aspect"
    bl_label = "Disable Editing Representation Item Shape Aspect"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        props.is_editing_item_shape_aspect = False
        props.is_adding_constituent = False


class EditRepresentationItemConstituent(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.edit_representation_item_constituent"
    bl_label = "Assign Material Constituent"
    bl_description = (
        "Make the selected items (or the active one) out of this material constituent, through a shape aspect "
        "named after it, and give them its material's style"
    )
    bl_options = {"REGISTER", "UNDO"}
    is_new: bpy.props.BoolProperty(
        name="Is New",
        description="Add the constituent named in the form first, instead of using the one chosen in the list",
        default=False,
        options={"SKIP_SAVE"},
    )

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        element = tool.Ifc.get_entity(obj)
        assert element
        props = tool.Geometry.get_object_geometry_props(obj)
        ifc_file = tool.Ifc.get()

        item_ids = tool.Geometry.get_selected_representation_items(props)
        if not item_ids:
            assert (active_item := props.active_item)
            item_ids = {active_item.ifc_definition_id}
        items = [ifc_file.by_id(i) for i in item_ids]

        choice = props.representation_item_constituent
        if self.is_new:
            self.split_constituent = None
            if not (constituent := self.add_constituent(element, props)):
                return {"CANCELLED"}
            tool.Geometry.assign_items_to_constituent(element, items, constituent)
            if self.split_constituent:
                # The other items were made of the single material, so make them out of its constituent. Items
                # with a style or shape aspect of their own are left alone.
                others = [
                    ifc_file.by_id(i.ifc_definition_id)
                    for i in props.items
                    if i.ifc_definition_id not in item_ids
                    and not i.shape_aspect
                    and (not i.surface_style or i.is_style_from_material)
                ]
                tool.Geometry.assign_items_to_constituent(element, others, self.split_constituent)
                items.extend(others)
        elif choice == "NONE":
            tool.Geometry.unassign_items_from_constituents(element, items)
        else:
            tool.Geometry.assign_items_to_constituent(element, items, ifc_file.by_id(int(choice)))

        props.is_editing_item_shape_aspect = False
        props.is_adding_constituent = False
        tool.Geometry.reload_representation(obj)
        restyled: set[int] = set()
        for item in items:
            restyled.update(tool.Geometry.get_nested_item_ids(item))
        tool.Geometry.reimport_item_objects(restyled)
        tool.Geometry.enable_editing_representation_items(obj)

    def add_constituent(
        self, element: ifcopenshell.entity_instance, props: "BIMObjectGeometryProperties"
    ) -> Union[ifcopenshell.entity_instance, None]:
        """Add the new constituent from the panel to the element's constituent set, creating the set if needed."""
        ifc_file = tool.Ifc.get()
        name = props.new_constituent_name.strip()
        if not name:
            single_material = tool.Geometry.get_element_single_material(element)
            name = tool.Geometry.get_free_constituent_name(
                tool.Geometry.get_material_constituent_set(element),
                "Unnamed",
                taken=[single_material.Name] if single_material else (),
            )
        if not (material_id := tool.Blender.get_enum_safe(props, "new_constituent_material")):
            self.report({"ERROR"}, "Choose a material for the new constituent")
            return None
        material = ifc_file.by_id(int(material_id))

        constituent_set = tool.Geometry.get_material_constituent_set(element)
        if constituent_set is None and (single_material := tool.Geometry.get_element_single_material(element)):
            if name == (single_material.Name or "Unnamed"):
                self.report({"ERROR"}, f"{name} is already the element's material, give the constituent another name")
                return None
            # Adding a second material turns the single one into a constituent set
            constituent_set = tool.Geometry.convert_material_to_constituent_set(element)
            self.split_constituent = constituent_set.MaterialConstituents[0]
        elif constituent_set is None:
            if current := ifcopenshell.util.element.get_material(element, should_skip_usage=True):
                self.report({"ERROR"}, f"The element's material is an {current.is_a()}, not a material constituent set")
                return None
            # Materials usually belong on the type, which occurrences inherit
            owner = ifcopenshell.util.element.get_type(element) or element
            constituent_set = ifcopenshell.api.material.add_material_set(
                ifc_file, name=owner.Name or "Unnamed", set_type="IfcMaterialConstituentSet"
            )
            ifcopenshell.api.material.assign_material(
                ifc_file, products=[owner], type="IfcMaterialConstituentSet", material=constituent_set
            )
        elif any(c.Name == name for c in constituent_set.MaterialConstituents or ()):
            self.report({"ERROR"}, f"There is already a constituent called {name}")
            return None
        return ifcopenshell.api.material.add_constituent(ifc_file, constituent_set, material, name=name)


class RemoveRepresentationItemFromShapeAspect(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.remove_representation_item_from_shape_aspect"
    bl_label = "Remove Representation Item From Shape Aspect"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = tool.Geometry.get_active_or_representation_obj()
        assert obj
        element = tool.Ifc.get_entity(obj)
        props = tool.Geometry.get_object_geometry_props(obj)
        ifc_file = tool.Ifc.get()

        assert props.active_item
        representation_item_id = props.active_item.ifc_definition_id
        representation_item = ifc_file.by_id(representation_item_id)
        shape_aspect = ifc_file.by_id(props.active_item.shape_aspect_id)

        # unassign items before removing items as removing items
        # might remove shape aspect
        if representation_item.StyledByItem:
            styles = tool.Geometry.get_shape_aspect_styles(element, shape_aspect, representation_item)
            self.remove_styles_from_item(representation_item, styles)
            tool.Geometry.reload_representation(obj)

        tool.Geometry.remove_representation_items_from_shape_aspect([representation_item], shape_aspect)

    def remove_styles_from_item(self, representation_item, styles):
        ifc_file = tool.Ifc.get()
        styled_item = representation_item.StyledByItem[0]
        new_styles = [s for s in styled_item.Styles if s not in styles]
        styled_item.Styles = new_styles

        for style_ in new_styles:
            if style_.is_a("IfcPresentationStyleAssignment"):
                new_assignment_styles = [s for s in styled_item.Styles if s not in styles]
                if not new_assignment_styles:
                    ifc_file.remove(style_)
                else:
                    style_.Styles = new_assignment_styles

        if not styled_item.Styles:
            ifc_file.remove(styled_item)


class ImportRepresentationItems(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.import_representation_items"
    bl_label = "Import Representation Items"
    bl_description = "Import representation items for the active object."
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = context.active_object
        assert obj
        props = tool.Geometry.get_geometry_props()
        if previous_obj := props.representation_obj:
            previous_obj.hide_set(False)
            if previous_obj != obj and tool.Geometry.get_object_geometry_props(previous_obj).is_editing:
                tool.Geometry.disable_editing_representation_items(previous_obj)
        props.representation_obj = obj
        obj.hide_set(True)
        tool.Geometry.lock_object(obj)

        props.is_changing_mode = True
        if props.mode != "ITEM":
            props.mode = "ITEM"
        props.is_changing_mode = False

        tool.Loader.load_settings()

        data = obj.data
        assert data
        if "ios_item_ids" in data:  # Has faces.
            item_ids = data["ios_item_ids"]
        elif "ios_edges_item_ids" in data:  # Has edges.
            item_ids = data["ios_edges_item_ids"]
        elif "ios_verts_item_ids" in data:  # Has only verts.
            item_ids = data["ios_verts_item_ids"]
        else:
            assert False, "Unexpected mesh type."

        if not item_ids:
            # It is possible that the user has created a shape that
            # IfcOpenShell cannot render (i.e. boolean clipped everything), but
            # we still want to edit items. I'm not sure the best way to handle
            # this, but for now perhaps we can detect when there are no
            # item_ids at all.
            representation = tool.Ifc.get_entity(data)
            item_ids = [i["item"].id() for i in ifcopenshell.util.representation.resolve_items(representation)]

        queue = list(set(item_ids))
        processed_ids = set()
        boolean_ids = set()
        while queue:
            item_id = queue.pop()
            if item_id in processed_ids:
                continue  # In theory, an item can be used multiple times (e.g. in a boolean stack).
            item = tool.Ifc.get().by_id(item_id)
            if item.is_a("IfcBooleanResult"):
                queue.append(item.FirstOperand.id())
                queue.append(item.SecondOperand.id())
                boolean_ids.add(item.SecondOperand.id())
                continue
            item_mesh = bpy.data.meshes.new("tmp")
            tool.Ifc.link(item, item_mesh)
            item_obj = bpy.data.objects.new("tmp", item_mesh)
            tool.Geometry.lock_scale(item_obj)
            tool.Geometry.name_item_object(item_obj, item)
            item_obj.matrix_world = obj.matrix_world
            bpy.context.collection.objects.link(item_obj)

            props.add_item_object(item_obj, item)
            tool.Geometry.import_item(item_obj)
            tool.Geometry.import_item_attributes(item_obj)

            if not tool.Geometry.is_movable(item):
                tool.Geometry.lock_object(item_obj)

            item_obj.select_set(True)  # so you can quickly hit tab again, for edit mode
            context.view_layer.objects.active = item_obj
            processed_ids.add(item_id)

        tool.Root.reload_item_decorator()

        element = tool.Ifc.get_entity(obj)
        if element:
            # The representation items list opens with item mode, and closes with it in disable_item_mode
            tool.Geometry.enable_editing_representation_items(obj)
        if (
            element
            and element.is_a("IfcAnnotation")
            and element.ObjectType
            in {
                "TEXT_LEADER",
                "DIMENSION",
                "RADIUS",
                "DIAMETER",
                "ANGLE",
                "FALL",
                "SLOPE_ANGLE",
                "SLOPE_FRACTION",
                "SLOPE_PERCENT",
                "STAIR_ARROW",
                "PLAN_LEVEL",
                "SECTION_LEVEL",
                "SECTION",
                "ELEVATION",
            }
        ):
            for item_obj_data in props.item_objs:
                item_obj = item_obj_data.obj
                if item_obj and isinstance(item_obj.data, bpy.types.Mesh) and item_obj.data.vertices:
                    item_obj.data["bonsai_first_vert_co"] = item_obj.data.vertices[0].co[:]


class UpdateItemAttributes(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.update_item_attributes"
    bl_label = "Update Item Attributes"
    bl_description = "Update item attributes in IFC and reload mesh for representation item"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        obj = context.active_object
        tool.Geometry.sync_item_positions()
        tool.Geometry.update_item_attributes(obj)
        tool.Geometry.reload_representation(tool.Geometry.get_geometry_props().representation_obj)
        tool.Geometry.import_item(obj)
        tool.Root.reload_item_decorator()


class NameProfile(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.name_profile"
    bl_label = "Name Profile"
    bl_description = "Add name to existing unnamed profile"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    extrusion_item_obj: bpy.props.StringProperty(name="Extrusion Item Object Name")
    profile_name: bpy.props.StringProperty(
        name="Profile Name",
        options={"SKIP_SAVE"},
    )

    if TYPE_CHECKING:
        extrusion_item_obj: str
        profile_name: str

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "profile_name")

    def _execute(self, context):
        if not self.profile_name:
            self.report({"INFO"}, "Profile name is not provided")
            return {"CANCELLED"}

        ifc_file = tool.Ifc.get()
        extrusion_item_obj = bpy.data.objects[self.extrusion_item_obj]
        mesh_props = tool.Geometry.get_mesh_props(extrusion_item_obj.data)
        extrusion = ifc_file.by_id(mesh_props.ifc_definition_id)
        assert extrusion.is_a("IfcSweptAreaSolid")
        profile = extrusion.SweptArea
        profile.ProfileName = self.profile_name
        bonsai.bim.handler.refresh_ui_data()  # Ensure enum is up to date.
        mesh_props.item_profile = str(profile.id())


class AddMeshlikeItem(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.add_meshlike_item"
    bl_label = "Add Meshlike Item"
    bl_options = {"REGISTER", "UNDO"}
    shape: bpy.props.StringProperty(name="Shape")

    def _execute(self, context):
        props = tool.Geometry.get_geometry_props()
        mesh = bpy.data.meshes.new("Tmp")
        obj = bpy.data.objects.new("Tmp", mesh)
        scene = bpy.context.scene
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bm = bmesh.new()
        matrix = props.representation_obj.matrix_world.copy()
        matrix.translation = context.scene.cursor.location
        matrix = props.representation_obj.matrix_world.inverted() @ matrix
        if self.shape == "CUBE":
            bmesh.ops.create_cube(bm, matrix=matrix, size=0.5)
        elif self.shape == "PLANE":
            bmesh.ops.create_grid(bm, matrix=matrix, size=0.5)
        elif self.shape == "CIRCLE":
            bmesh.ops.create_circle(bm, matrix=matrix, radius=0.25, segments=16, cap_ends=True)
        elif self.shape == "UVSPHERE":
            bmesh.ops.create_uvsphere(bm, matrix=matrix, radius=0.25, u_segments=16, v_segments=16)
        elif self.shape == "ICOSPHERE":
            bmesh.ops.create_icosphere(bm, matrix=matrix, radius=0.25, subdivisions=2)
        elif self.shape == "CYLINDER":
            # Cone is legitimate.
            bmesh.ops.create_cone(bm, matrix=matrix, radius1=0.25, radius2=0.25, depth=0.5, segments=16, cap_ends=True)

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj.matrix_world = props.representation_obj.matrix_world
        obj.show_in_front = True
        tool.Geometry.lock_object(obj)

        builder = ifcopenshell.util.shape_builder.ShapeBuilder(tool.Ifc.get())
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        rep_obj = tool.Geometry.get_geometry_props().representation_obj
        assert rep_obj
        assert isinstance(obj.data, bpy.types.Mesh)
        verts = tool.Blender.get_verts_coordinates(obj.data.vertices)
        verts = verts.astype("d")
        if (coordinate_offset := tool.Geometry.get_cartesian_point_offset(rep_obj)) is not None:
            verts += coordinate_offset
        verts /= unit_scale
        faces = [p.vertices[:] for p in obj.data.polygons]

        representation = tool.Geometry.get_active_representation(props.representation_obj)
        representation = ifcopenshell.util.representation.resolve_representation(representation)

        if tool.Ifc.get().schema == "IFC2X3" or representation.RepresentationType in ("Brep", "AdvancedBrep"):
            item = builder.faceted_brep(verts, faces)
        else:
            item = builder.mesh(verts, faces)

        props.add_item_object(obj, item)
        representation.Items = list(representation.Items) + [item]
        tool.Geometry.reload_representation(props.representation_obj)
        tool.Geometry.name_item_object(obj, item)
        tool.Ifc.link(item, obj.data)
        tool.Root.reload_item_decorator()


class AddSweptAreaSolidItem(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.add_swept_area_solid_item"
    bl_label = "Add Swept Area Solid Item"
    bl_options = {"REGISTER", "UNDO"}
    shape: bpy.props.StringProperty(name="Shape")

    def _execute(self, context):
        props = tool.Geometry.get_geometry_props()
        mesh = bpy.data.meshes.new("Tmp")
        obj = bpy.data.objects.new("Tmp", mesh)
        scene = bpy.context.scene
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)

        matrix = props.representation_obj.matrix_world.copy()
        matrix.translation = context.scene.cursor.location
        rep_matrix = tool.Geometry.get_true_matrix_world(props.representation_obj)
        local_matrix = np.linalg.inv(rep_matrix) @ np.array(matrix)

        obj.show_in_front = True
        obj.matrix_world = matrix
        tool.Geometry.record_object_position(obj)

        builder = ifcopenshell.util.shape_builder.ShapeBuilder(tool.Ifc.get())
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        if self.shape == "CUBE":
            curve = builder.rectangle(size=Vector((0.5, 0.5)) / unit_scale)
        elif self.shape == "CYLINDER":
            curve = builder.circle(radius=0.25 / unit_scale)
        else:
            assert False, self.shape
        item = builder.extrude(
            curve,
            magnitude=0.5 / unit_scale,
            position=local_matrix[:3, 3],
            position_x_axis=local_matrix[:3, 0],
            position_z_axis=local_matrix[:3, 2],
        )

        representation = tool.Geometry.get_active_representation(props.representation_obj)
        representation = ifcopenshell.util.representation.resolve_representation(representation)

        props.add_item_object(obj, item)
        representation.Items = list(representation.Items) + [item]
        tool.Geometry.reload_representation(props.representation_obj)

        tool.Geometry.name_item_object(obj, item)
        assert isinstance(obj.data, bpy.types.Mesh)
        tool.Ifc.link(item, obj.data)
        tool.Geometry.import_item(obj)
        tool.Geometry.import_item_attributes(obj)
        tool.Root.reload_item_decorator()


class AddCurvelikeItem(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.add_curvelike_item"
    bl_label = "Add Curvelike Item"
    bl_options = {"REGISTER", "UNDO"}
    CurveShape = Literal["LINE", "CIRCLE", "ELLIPSE"]

    shape: bpy.props.EnumProperty(name="Shape", items=[(i, i, i) for i in get_args(CurveShape)])

    if TYPE_CHECKING:
        shape: CurveShape

    def _execute(self, context):
        props = tool.Geometry.get_geometry_props()

        representation = tool.Geometry.get_active_representation(props.representation_obj)
        is_2d = representation.ContextOfItems.ContextType == "Plan"
        representation = ifcopenshell.util.representation.resolve_representation(representation)

        mesh = bpy.data.meshes.new("Tmp")
        obj = bpy.data.objects.new("Tmp", mesh)
        scene = bpy.context.scene
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        tool.Geometry.lock_object(obj)

        matrix = props.representation_obj.matrix_world.copy()
        matrix.translation = context.scene.cursor.location
        rep_matrix = tool.Geometry.get_true_matrix_world(props.representation_obj)
        local_matrix = np.linalg.inv(rep_matrix) @ np.array(matrix)

        obj.show_in_front = True
        obj.matrix_world = matrix
        tool.Geometry.record_object_position(obj)

        ifc_file = tool.Ifc.get()
        builder = ifcopenshell.util.shape_builder.ShapeBuilder(ifc_file)
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(ifc_file)

        offset = local_matrix[:2, 3] / unit_scale
        if not is_2d:
            offset = np.append(offset, 0.0)

        if self.shape == "LINE":
            if is_2d:
                points = [Vector((0, 0)), Vector((0.5 / unit_scale, 0))]
            else:
                points = [Vector((0, 0, 0)), Vector((0.5 / unit_scale, 0, 0))]
            item = builder.polyline(points=points, position_offset=offset)
        elif self.shape == "CIRCLE":
            item = builder.circle(radius=0.25 / unit_scale, center=offset)
        elif self.shape == "ELLIPSE":
            item = ifc_file.create_entity(
                "IfcEllipse",
                Position=builder.create_axis2_placement_2d(),
                SemiAxis1=0.25 / unit_scale,
                SemiAxis2=0.125 / unit_scale,
            )
        else:
            assert_never(self.shape)

        props.add_item_object(obj, item)
        representation.Items = list(representation.Items) + [item]
        tool.Geometry.reload_representation(props.representation_obj)

        tool.Geometry.name_item_object(obj, item)
        assert isinstance(obj.data, bpy.types.Mesh)
        tool.Ifc.link(item, obj.data)
        tool.Geometry.import_item(obj)
        tool.Geometry.import_item_attributes(obj)


class AddHalfSpaceSolidItem(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.add_half_space_solid_item"
    bl_label = "Add Half Space Solid Item"
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        if (
            not tool.Blender.get_selected_objects()
            or not (active_obj := tool.Blender.get_active_object())
            or not tool.Geometry.is_representation_item(active_obj)
        ):
            # In theory we can have half space solid as a top level item but let's not go there today.
            self.report({"ERROR"}, "Select an item to apply the half space solid to.")
            return {"CANCELLED"}

        props = tool.Geometry.get_geometry_props()
        mesh = bpy.data.meshes.new("Tmp")
        obj = bpy.data.objects.new("Tmp", mesh)
        scene = bpy.context.scene
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)

        matrix = props.representation_obj.matrix_world.copy()
        matrix.translation = context.scene.cursor.location
        rep_matrix = tool.Geometry.get_true_matrix_world(props.representation_obj)
        local_matrix = np.linalg.inv(rep_matrix) @ np.array(matrix)

        obj.show_in_front = True
        obj.matrix_world = matrix
        tool.Geometry.record_object_position(obj)

        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        builder = ifcopenshell.util.shape_builder.ShapeBuilder(tool.Ifc.get())
        location = local_matrix[:3, 3] / unit_scale
        item = builder.half_space_solid(builder.plane(location=location))
        props.add_item_object(obj, item)

        representation = tool.Geometry.get_active_representation(props.representation_obj)
        representation = ifcopenshell.util.representation.resolve_representation(representation)

        representation.Items = list(representation.Items) + [item]
        tool.Geometry.reload_representation(props.representation_obj)

        tool.Geometry.name_item_object(obj, item)
        assert isinstance(obj.data, bpy.types.Mesh)
        tool.Ifc.link(item, obj.data)
        tool.Geometry.import_item(obj)

        # TODO refactor to core and not rely on selection
        tool.Blender.select_and_activate_single_object(context, active_obj)
        tool.Blender.select_object(obj)
        bpy.ops.bim.add_boolean()


class OverrideMoveMacro(bpy.types.Macro):
    bl_idname = "bim.override_move_macro"
    bl_label = "IFC Move Aggregate"
    bl_description = "Move selected items.\n\nAutomatically select all parts of an aggregate/nesting to move."
    bl_options = {"REGISTER", "UNDO"}


class OverrideMoveSelect(bpy.types.Operator):
    bl_idname = "bim.override_move_select"
    bl_label = "IFC Move Select"
    bl_description = "Select items for IFC Move Aggregate."
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    def execute(self, context):
        # Deep magick from the dawn of time
        if tool.Ifc.get():
            IfcStore.execute_ifc_operator(self, context)
            if self.new_active_obj:
                context.view_layer.objects.active = self.new_active_obj
            return {"FINISHED"}

        return {"FINISHED"}

    def _execute(self, context):
        # Get filling objects
        selection: list[bpy.types.Object] = []
        for obj in context.selected_objects:
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            selection.append(obj)
            for rel in getattr(element, "HasOpenings", []) or []:
                opening = rel.RelatedOpeningElement
                for rel2 in getattr(opening, "HasFillings", []) or []:
                    filling = rel2.RelatedBuildingElement
                    selection.append(tool.Ifc.get_object(filling))
        for obj in selection:
            obj.select_set(True)
            self.new_active_obj = obj

        # Get aggregates
        props = tool.Aggregate.get_aggregate_props()
        not_editing_objs = [obj for o in props.not_editing_objects if (obj := o.obj)]
        aggregates_to_move: list[bpy.types.Object] = []
        for obj in context.selected_objects:
            self.new_active_obj = None
            if obj in not_editing_objs:
                obj.select_set(False)
                continue
            if obj == props.editing_aggregate:
                continue
            element = tool.Ifc.get_entity(obj)
            if not element or not element.is_a("IfcElement"):
                continue

            if parts := ifcopenshell.util.element.get_parts(element):
                aggregates_to_move.append(tool.Ifc.get_object(element))
                aggregates_to_move.extend(tool.Ifc.get_object(e) for e in tool.Aggregate.get_parts_recursively(element))
                continue

            # Controls the aggregate level it should consider to move
            aggregate = None
            if aggregates := tool.Aggregate.get_aggregates_recursively(element):
                aggregate = aggregates[-1]
                if props.in_aggregate_mode:
                    current_aggregate_index = aggregates.index(tool.Ifc.get_entity(props.editing_aggregate))
                    aggregate = aggregates[current_aggregate_index - 1]
                    if tool.Ifc.get_entity(props.editing_aggregate) == aggregates[0]:
                        aggregate = aggregates[0]

            if not parts and props.in_aggregate_mode and aggregate == tool.Ifc.get_entity(props.editing_aggregate):
                continue
            if aggregate:
                aggregates_to_move.append(tool.Ifc.get_object(aggregate))
                obj.select_set(False)

        if aggregates_to_move:
            for obj in set(aggregates_to_move):
                obj.select_set(True)
                for part in tool.Aggregate.get_parts_recursively(tool.Ifc.get_entity(obj)):
                    part_obj = tool.Ifc.get_object(part)
                    part_obj.select_set(True)
                self.new_active_obj = obj
            return {"FINISHED"}

        # Get arrays
        ifc_file = tool.Ifc.get()
        array_parents_to_move: list[bpy.types.Object] = []
        for obj in list(context.selected_objects):
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            pset = ifcopenshell.util.element.get_pset(element, "BBIM_Array")
            if not pset:
                continue
            parent_element = ifc_file.by_guid(pset["Parent"])
            parent_obj = tool.Ifc.get_object(parent_element)
            if parent_obj not in array_parents_to_move:
                array_parents_to_move.append(parent_obj)
            if element.GlobalId != pset["Parent"]:
                obj.select_set(False)

        if array_parents_to_move:
            for parent_obj in array_parents_to_move:
                parent_element = tool.Ifc.get_entity(parent_obj)
                for array_obj in tool.Array.get_all_objects(parent_element):
                    array_obj.select_set(True)
                self.new_active_obj = parent_obj
            return {"FINISHED"}

        # Get nests
        props = tool.Nest.get_nest_props()
        not_editing_objs = [o.obj for o in props.not_editing_objects]
        nests_to_move = []
        for obj in context.selected_objects:
            self.new_active_obj = None
            if obj in not_editing_objs:
                obj.select_set(False)
                continue
            if obj == props.editing_nest:
                continue
            element = tool.Ifc.get_entity(obj)
            if not element or not element.is_a("IfcElement"):
                continue
            components = ifcopenshell.util.element.get_components(element)
            if components:
                nests_to_move.append(tool.Ifc.get_object(element))
                continue
            if not components and props.in_nest_mode:
                continue
            nest = ifcopenshell.util.element.get_nest(element)
            if nest:
                nests_to_move.append(tool.Ifc.get_object(nest))
                obj.select_set(False)
        nests_to_move = set(nests_to_move)

        if nests_to_move:
            for obj in nests_to_move:
                obj.select_set(True)
                for component in tool.Nest.get_components_recursively(tool.Ifc.get_entity(obj)):
                    component_obj = tool.Ifc.get_object(component)
                    component_obj.select_set(True)
                self.new_active_obj = obj
            return {"FINISHED"}

        return {"FINISHED"}


class EditRepresentationItemLayer(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.edit_representation_item_layer"
    bl_label = "Edit Representation Item Layer"
    bl_description = "Edit presentation layer for the active representation item."
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        ifc_file = tool.Ifc.get()
        obj = context.active_object
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        new_layer = ifc_file.by_id(int(props.representation_item_layer))

        assert props.active_item
        item = ifc_file.by_id(int(props.active_item.ifc_definition_id))
        item_layer = next(iter(item.LayerAssignment), None)

        # We assume just 1 layer can be assigned to representation item.
        if item_layer:
            # Same layer is already assigned.
            if item_layer == new_layer:
                props.is_editing_item_layer = False
                return {"FINISHED"}
            ifcopenshell.api.layer.unassign_layer(ifc_file, [item], item_layer)

        ifcopenshell.api.layer.assign_layer(ifc_file, [item], new_layer)
        props.is_editing_item_layer = False
        return {"FINISHED"}


class UnassignRepresentationItemLayer(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.unassign_representation_item_layer"
    bl_label = "Unassign Representation Item Layer"
    bl_description = "Unassign presentation layer from the active representation item."
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        ifc_file = tool.Ifc.get()
        obj = context.active_object
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        item = ifc_file.by_id(props.active_item.ifc_definition_id)
        layer = item.LayerAssignment[0]  # If there is no layer, then button is not visible in UI.
        ifcopenshell.api.layer.unassign_layer(ifc_file, [item], layer)
        return {"FINISHED"}


class AssignRepresentationLayer(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.assign_representation_layer"
    bl_label = "Assign Representation Layer"
    bl_description = "Assign presentation layer to the active representation."
    bl_options = {"REGISTER", "UNDO"}

    def _execute(self, context):
        ifc_file = tool.Ifc.get()
        obj = context.active_object
        assert obj
        props = tool.Geometry.get_object_geometry_props(obj)
        new_layer = ifc_file.by_id(int(props.representation_layer))

        representation = tool.Geometry.get_active_representation(obj)
        assert representation
        item_layers = representation.LayerAssignments

        # On practice enum doesn't display already assigned layers
        # but let's double check.
        if new_layer in item_layers:
            props.is_adding_representation_layer = False
            return {"FINISHED"}

        ifcopenshell.api.layer.assign_layer(ifc_file, [representation], new_layer)
        props.is_adding_representation_layer = False
        return {"FINISHED"}


class UnassignRepresentationLayer(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.unassign_representation_layer"
    bl_label = "Unassign Representation Layer"
    bl_description = "Unassign presentation layer from the active representation."
    bl_options = {"REGISTER", "UNDO"}

    layer_id: bpy.props.IntProperty()

    def _execute(self, context):
        ifc_file = tool.Ifc.get()
        obj = context.active_object
        assert obj

        representation = tool.Geometry.get_active_representation(obj)
        assert representation

        layer = ifc_file.by_id(self.layer_id)
        ifcopenshell.api.layer.unassign_layer(ifc_file, [representation], layer)
        return {"FINISHED"}


class CreateInstance(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.create_instance"
    bl_label = "IFC Create Instance"
    bl_description = "Create an instance of the type associated with the active object."
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        if not (obj := context.active_object) or not tool.Ifc.get_entity(obj):
            cls.poll_message_set("Active object is not an IFC element.")
            return False
        return True

    def _execute(self, context):
        assert (obj := context.active_object)
        assert (element := tool.Ifc.get_entity(obj))

        relating_type = ifcopenshell.util.element.get_type(element)
        if not relating_type:
            self.report({"ERROR"}, "Active object has no associated type")
            return {"CANCELLED"}

        try:
            props = tool.Model.get_model_props()
            props.ifc_class = relating_type.is_a()
            props.relating_type_id = str(relating_type.id())
        except:
            self.report({"ERROR"}, "You must be using the Multiobject Tool or the relevant editing tool")
            return {"CANCELLED"}

        bpy.ops.bim.hotkey(hotkey="S_A")

        return {"FINISHED"}
