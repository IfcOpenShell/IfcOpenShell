# This file was generated with the assistance of an AI coding tool.
from dataclasses import replace
from pathlib import Path

import bpy
import ifcopenshell.util.pset
from bpy_extras.io_utils import ExportHelper, ImportHelper

import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from bonsai.core.numbering import plan_numbers
from bonsai.core.numbering_settings import decode_settings, encode_settings
from bonsai.tool import numbering
from bonsai.tool import numbering_storage as storage

from . import prop


class NumberingHistoryFeedback(bpy.types.Operator):
    bl_idname = "bim.numbering_history_feedback"
    bl_label = "IFC Naming and Numbering History Feedback"
    bl_options = {"INTERNAL"}

    message: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        manager = context.window_manager
        self._timer = manager.event_timer_add(0.01, window=context.window)
        manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        self.cancel(context)
        self.report({"INFO"}, self.message)
        return {"FINISHED"}

    def cancel(self, context):
        context.window_manager.event_timer_remove(self._timer)


def _report_numbering_history(message):
    if bpy.app.background:
        return
    requested_window = bpy.context.window

    def report():
        if not NumberingHistoryFeedback.is_registered:
            return None
        windows = bpy.context.window_manager.windows
        window = requested_window if requested_window in windows[:] else next(iter(windows), None)
        if window is not None:
            # A modal operator sends its report to Blender's regular status banner.
            with bpy.context.temp_override(window=window):
                bpy.ops.bim.numbering_history_feedback("INVOKE_DEFAULT", message=message)
        return None

    bpy.app.timers.register(report)


class _NumberingMutation:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(tool.Ifc.get())

    def execute(self, context):
        try:
            action = self.prepare(context)
        except (ValueError, RuntimeError) as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        if action is None:
            return {"CANCELLED"}
        self._numbering_action = action
        try:
            return IfcStore.execute_ifc_operator(self, context)
        finally:
            del self._numbering_action

    def _execute(self, context):
        self._numbering_action()
        return {"FINISHED"}


def calculate_changes(context, props, *, clear_only=False, selected_names=None):
    settings = prop.read_settings(props)
    model = tool.Ifc.get()
    uses_storeys = ("ordinal", "storey") in settings.options.required_queries()
    overrides = storage.read_storey_overrides(model) if uses_storeys else None
    scope = numbering.collect_scope(
        context, settings, storey_overrides=overrides.values if overrides else None, selected_names=selected_names
    )
    if not scope.items:
        raise ValueError("There are no IFC elements in the numbering scope.")
    if settings.save_type == "Pset":
        custom = settings.pset_name in ("Custom Pset", "Custom")
        pset_name = settings.custom_pset_name if custom else settings.pset_name
        # A set that is neither Common nor a schema template, such as EPset_Status, is written as a custom set.
        templates = ifcopenshell.util.pset.get_template(model.schema_identifier)
        custom = custom or (pset_name != "Common" and not templates.get_by_name(pset_name))
        target = storage.NumberingTarget(pset_name=pset_name, property_name=settings.property_name, custom_pset=custom)
    else:
        target = storage.NumberingTarget(attribute=settings.attribute_name)
    result = None if clear_only else plan_numbers(scope.items, settings.options)
    clear_ids = (
        tuple(item.step_id for item in scope.items) if clear_only else scope.outside_ids if props.remove_toggle else ()
    )
    duplicate_ids = numbering.collect_duplicate_ids(model, settings) if settings.check_duplicates_toggle else ()
    changes = storage.prepare_changes(
        model, result.assignments if result else (), clear_ids, target, duplicate_ids=duplicate_ids
    )
    warnings = list(changes.warnings)
    if result and result.missing:
        warnings.append(f"{len(result.missing)} elements have no value for a .count variable and use x.")
    if overrides and overrides.invalid_ids:
        warnings.append(f"Invalid storey indices: {overrides.invalid_ids}. Automatic indices will be used.")
    return model, changes, warnings


class _ElementNumbers(_NumberingMutation):
    clear_only = False

    def calculate(self, context):
        state = context.scene.BIMNumberingProperties
        selected_names = None
        if self.use_dialog:
            state = context.window_manager.BIMNumberingDraft
            if state.dialog_model != str(id(tool.Ifc.get())) or state.dialog_result:
                raise ValueError("Reopen Naming and Numbering with the desired selection.")
            if state.dialog_page != "REVIEW":
                raise ValueError("Open Storage and Review before applying numbers.")
            selected_names = prop.opening_selection(state)
        return calculate_changes(context, state, clear_only=self.clear_only, selected_names=selected_names)

    def invoke(self, context, event):
        try:
            _, changes, warnings = self.calculate(context)
        except (ValueError, RuntimeError) as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        self._summary = (changes.assigned, changes.cleared, warnings)
        return context.window_manager.invoke_props_dialog(self, width=420)

    def draw(self, context):
        assigned, cleared, warnings = self._summary
        self.layout.label(text=f"Assign: {assigned}   Clear: {cleared}")
        if warnings:
            self.layout.label(text=f"{len(warnings)} warnings. See the operator report.", icon="ERROR")

    def prepare(self, context):
        model, changes, warnings = self.calculate(context)
        if not changes.changes:
            for warning in warnings:
                self.report({"WARNING"}, warning)
            self.report({"INFO"}, "No numbering values need to change.")
            return None

        def mutate():
            storage.apply_changes(model, changes)
            for change in changes.changes:
                if change.pset_name is None and change.field in {"Name", "AxisTag"}:
                    entity = model.by_id(change.step_id)
                    if obj := tool.Ifc.get_object(entity):
                        tool.Root.set_object_name(obj, entity)
            for warning in warnings:
                self.report({"WARNING"}, warning)
            if self.use_dialog:
                draft = context.window_manager.BIMNumberingDraft
                saved = context.scene.BIMNumberingProperties
                prop.apply_settings(saved, prop.read_settings(draft))
                saved.preset_name = draft.preset_name
                draft.dialog_result = f"Assigned {changes.assigned}; cleared {changes.cleared}."
            count = len(changes.changes)
            suffix = "1 change" if count == 1 else f"{count} changes"
            IfcStore.add_transaction_operation(
                self,
                rollback=lambda _: _report_numbering_history(f"IFC Naming and Numbering undone ({suffix})."),
                commit=lambda _: _report_numbering_history(f"IFC Naming and Numbering redone ({suffix})."),
            )
            self.report({"INFO"}, f"Assigned {changes.assigned}; cleared {changes.cleared}.")

        return mutate


class AssignNumbers(bpy.types.Operator, _ElementNumbers):
    bl_idname = "bim.assign_numbers"
    bl_label = "Assign Numbers"
    bl_options = {"REGISTER", "UNDO"}
    use_dialog: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})


class RemoveNumbers(bpy.types.Operator, _ElementNumbers):
    bl_idname = "bim.remove_numbers"
    bl_label = "Remove Numbers"
    bl_options = {"REGISTER", "UNDO"}
    use_dialog: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    clear_only = True


class SaveNumberingPreset(bpy.types.Operator, _NumberingMutation):
    bl_idname = "bim.save_numbering_preset"
    bl_label = "Save Numbering Preset"
    bl_options = {"REGISTER", "UNDO"}

    def prepare(self, context):
        props, model = prop.get_properties(context), tool.Ifc.get()
        name = props.preset_name.strip()
        storage.validate_preset_name(name)
        payload = encode_settings(prop.read_settings(props))
        numbering.collect_duplicate_ids(model, prop.read_settings(props))
        if storage.read_presets(model).get(name) == payload:
            return None
        return lambda: storage.write_preset(model, name, payload)


class DeleteNumberingPreset(bpy.types.Operator, _NumberingMutation):
    bl_idname = "bim.delete_numbering_preset"
    bl_label = "Delete Numbering Preset"
    bl_options = {"REGISTER", "UNDO"}

    def prepare(self, context):
        model, name = tool.Ifc.get(), prop.get_properties(context).preset_name.strip()
        if name in storage.read_presets(model):
            return lambda: storage.write_preset(model, name, None)
        return None


class ClearNumberingPresets(bpy.types.Operator, _NumberingMutation):
    bl_idname = "bim.clear_numbering_presets"
    bl_label = "Clear All Numbering Presets"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def prepare(self, context):
        model = tool.Ifc.get()
        if storage.read_presets(model):
            return lambda: storage.clear_presets(model)
        return None


def _apply_preset(operator, context, payload):
    decoded = decode_settings(payload)
    if model := tool.Ifc.get():
        numbering.collect_duplicate_ids(model, decoded.settings)
    state = prop.get_properties(context)
    settings = decoded.settings
    if state.dialog_model:
        settings = replace(
            settings,
            selected_toggle=state.selected_toggle,
            visible_toggle=state.visible_toggle,
            structural_only=state.structural_only,
        )
    prop.apply_settings(state, settings)
    prop.refresh_dialog(state, context)
    if decoded.unknown_keys:
        operator.report({"WARNING"}, "Ignored preset fields: " + ", ".join(decoded.unknown_keys))


class LoadNumberingPreset(bpy.types.Operator):
    bl_idname = "bim.load_numbering_preset"
    bl_label = "Load Numbering Preset"
    bl_options = {"UNDO"}

    name: bpy.props.StringProperty()

    def execute(self, context):
        try:
            state = prop.get_properties(context)
            selected = self.name or state.preset_name.strip()
            payload = storage.read_presets(tool.Ifc.get())[selected]
            _apply_preset(self, context, payload)
            state.preset_name = selected
        except (KeyError, ValueError, RuntimeError) as error:
            self.report({"WARNING"}, f"Could not load numbering preset: {error}")
            return {"CANCELLED"}
        return {"FINISHED"}


class ImportNumberingPreset(bpy.types.Operator, ImportHelper):
    bl_idname = "bim.import_numbering_preset"
    bl_label = "Import Numbering Preset"
    bl_description = "Load numbering settings from a JSON file"
    bl_options = {"UNDO"}
    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={"HIDDEN"})

    def execute(self, context):
        try:
            _apply_preset(self, context, Path(self.filepath).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, RuntimeError) as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class ExportNumberingPreset(bpy.types.Operator, ExportHelper):
    bl_idname = "bim.export_numbering_preset"
    bl_label = "Export Numbering Preset"
    bl_description = "Save the current numbering settings to a JSON file"
    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={"HIDDEN"})

    def execute(self, context):
        try:
            payload = encode_settings(prop.read_settings(prop.get_properties(context)))
            Path(self.filepath).write_text(payload + "\n", encoding="utf-8")
        except (OSError, ValueError) as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SetNumberingStoreyOverride(bpy.types.Operator, _NumberingMutation):
    bl_idname = "bim.set_numbering_storey_override"
    bl_label = "Edit Storey Index"
    bl_options = {"REGISTER", "UNDO"}

    storey_id: bpy.props.IntProperty(min=0, options={"HIDDEN"})
    storey_guid: bpy.props.StringProperty(options={"HIDDEN"})
    storey_name: bpy.props.StringProperty(options={"HIDDEN"})
    index: bpy.props.StringProperty(name="Storey Index", maxlen=32)
    reset: bpy.props.BoolProperty(default=False, options={"HIDDEN"})

    @classmethod
    def description(cls, context, properties):
        return "Restore the automatic storey index" if properties.reset else "Set a custom index for this storey"

    def get_storey(self, model):
        storey = model.by_id(self.storey_id) if self.storey_id else None
        if not storey or not storey.is_a("IfcBuildingStorey") or storey.GlobalId != self.storey_guid:
            raise ValueError("Select an IFC building storey.")
        return storey

    def invoke(self, context, event):
        if self.reset:
            return self.execute(context)
        model = tool.Ifc.get()
        try:
            storey = self.get_storey(model)
        except (ValueError, RuntimeError) as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        self.storey_name = storey.Name or "Unnamed Storey"
        overrides = storage.read_storey_overrides(model)
        self.index = str(numbering.get_storey_indices(model, overrides.values)[storey.id()])
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        if self.storey_name:
            self.layout.label(text=self.storey_name)
        self.layout.prop(self, "index")

    def prepare(self, context):
        model = tool.Ifc.get()
        storey_id = self.get_storey(model).id()
        try:
            value = None if self.reset else int(self.index.strip())
        except ValueError as error:
            raise ValueError("Enter a whole number for the storey index.") from error
        overrides = storage.read_storey_overrides(model)
        if value == overrides.values.get(storey_id) and storey_id not in overrides.invalid_ids:
            return None
        return lambda: storage.write_storey_override(model, storey_id, value)
