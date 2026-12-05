# This file was generated with the assistance of an AI coding tool.
import json

import bpy

import bonsai.tool as tool
from bonsai.core.numbering import NumberingItem, format_counter, plan_numbers
from bonsai.core.numbering_settings import NumberingSettings
from bonsai.tool import numbering, numbering_storage

from . import operator, prop

COUNTERS = (("element", "Element", "{E}"), ("type", "Class", "{T}"), ("storey", "Storey", "{S}"))


def _counter_start_text(value, system):
    return format_counter(value, system, width=2)


def _parse_counter_start(text, system):
    text = text.strip().lower()
    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    if negative:
        text = text[1:-1] if text.startswith("(") else text[1:]
    if system in ("lower_letter", "upper_letter") and text != "0":
        if not text or not all("a" <= letter <= "z" for letter in text):
            raise ValueError("Enter letters such as a, z or aa, or enter 0.")
        value = 0
        for letter in text:
            value = value * 26 + ord(letter) - ord("a") + 1
    elif text.isascii() and text.isdecimal():
        value = int(text)
    else:
        raise ValueError("Enter a whole number.")
    return -value if negative else value


class EditNumberingStart(bpy.types.Operator):
    bl_idname = "bim.edit_numbering_start"
    bl_label = "Edit Counter Start"
    bl_description = "Change the start value in the selected numbering system"

    counter: bpy.props.EnumProperty(items=tuple((key, label, "") for key, label, _ in COUNTERS))
    step: bpy.props.IntProperty(min=-1, max=1, options={"HIDDEN"})
    value: bpy.props.StringProperty(name="Start", maxlen=32)

    def invoke(self, context, event):
        if self.step:
            return self.execute(context)
        state = prop.get_properties(context)
        self.value = _counter_start_text(
            getattr(state, f"initial_{self.counter}_number"), getattr(state, f"{self.counter}_numbering")
        )
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        state = prop.get_properties(context)
        field = f"initial_{self.counter}_number"
        try:
            if self.step:
                start = getattr(state, field) + self.step
            else:
                start = _parse_counter_start(self.value, getattr(state, f"{self.counter}_numbering"))
            if not -(2**31) <= start < 2**31:
                raise ValueError("Start value is out of range.")
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        setattr(state, field, start)
        return {"FINISHED"}


class ToggleNumberingClass(bpy.types.Operator):
    bl_idname = "bim.toggle_numbering_class"
    bl_label = "Choose IFC Classes"

    ifc_class: bpy.props.StringProperty()

    def execute(self, context):
        state = prop.get_properties(context)
        if self.ifc_class in ("", "All"):
            state.selected_types = self.ifc_class
            return {"FINISHED"}
        classes = set(prop.selected_class_names(state)) - {"All"}
        classes.symmetric_difference_update({self.ifc_class})
        state.selected_types = ", ".join(sorted(classes))
        return {"FINISHED"}


class BIM_UL_numbering_classes(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        selected = item.name in prop.selected_class_names(data)
        row = layout.row()
        row.operator(
            "bim.toggle_numbering_class",
            text=item.name,
            icon="CHECKBOX_HLT" if selected else "CHECKBOX_DEHLT",
            emboss=False,
        ).ifc_class = item.name
        count = row.row()
        count.alignment = "RIGHT"
        count.label(text=str(item.count))

    def filter_items(self, context, data, property):
        query = data.class_filter.strip().casefold()
        if not query:
            return [], []
        return [self.bitflag_filter_item if query in row.name.casefold() else 0 for row in getattr(data, property)], []


def change_columns(layout, element, destination, before, after, *, icon="NONE"):
    row = layout.split(factor=0.36, align=True)
    row.label(text=element, icon=icon)
    values = row.split(factor=0.4, align=True)
    values.label(text=destination)
    numbers = values.row(align=True)
    numbers.label(text=before)
    numbers.label(text=after)


class BIM_UL_numbering_review(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        change_columns(
            layout, item.name, item.destination, item.previous, item.resulting, icon="X" if item.clear else "NONE"
        )


def refresh_dialog_lists(state, context):
    if state.dialog_page == "NUMBERING":
        return
    state.preview_error = ""
    if state.dialog_page == "ELEMENTS":
        state.class_rows.clear()
        if not state.parent_type:
            state.preview_error = "Enter a parent IFC class."
            return
        try:
            settings = NumberingSettings(
                parent_type=state.parent_type,
                selected_toggle=state.selected_toggle,
                visible_toggle=state.visible_toggle,
                structural_only=state.structural_only,
            )
            counts = numbering.get_class_counts(context, settings, selected_names=prop.opening_selection(state))
        except (ValueError, RuntimeError) as error:
            state.preview_error = str(error)
            return
        selected = set(prop.selected_class_names(state)) - {"All"}
        for ifc_class in sorted(counts.keys() | selected):
            item = state.class_rows.add()
            item.name = ifc_class
            item.count = counts.get(ifc_class, 0)
        return

    state.review_rows.clear()
    clear_only = state.dialog_action == "CLEAR"
    try:
        model, changes, warnings = operator.calculate_changes(
            context, state, clear_only=clear_only, selected_names=prop.opening_selection(state)
        )
    except (ValueError, RuntimeError) as error:
        state.preview_error = str(error)
        return
    clear_scope = " outside scope" if state.remove_toggle and not clear_only else ""
    state.review_summary = (
        f"{changes.assigned} to assign  ·  {changes.cleared} to clear{clear_scope}  ·  {changes.skipped} unchanged"
    )
    state.review_warnings = json.dumps(warnings)
    for change in sorted(changes.changes, key=lambda change: not change.clear):
        entity = model.by_id(change.step_id)
        item = state.review_rows.add()
        item.name = f"{getattr(entity, 'Name', None) or entity.is_a()} (#{change.step_id})"
        item.destination = f"{change.pset_name}.{change.field}" if change.pset_name else change.field
        item.previous = change.previous or "—"
        item.resulting = change.resulting or "—"
        item.clear = change.clear


class BIM_MT_numbering_presets(bpy.types.Menu):
    bl_label = "Saved Numbering Presets"

    def draw(self, context):
        model = tool.Ifc.get()
        try:
            presets = numbering_storage.read_presets(model) if model else {}
        except ValueError:
            presets = {}
        if not presets:
            self.layout.label(text="No saved presets.")
        for name in sorted(presets, key=str.casefold):
            self.layout.operator("bim.load_numbering_preset", text=name).name = name


class BIM_MT_numbering_preset_actions(bpy.types.Menu):
    bl_label = "Preset Actions"

    def draw(self, context):
        layout = self.layout
        layout.operator_context = "INVOKE_DEFAULT"
        layout.operator("bim.import_numbering_preset", text="Import JSON", icon="IMPORT")
        layout.operator("bim.export_numbering_preset", text="Export JSON", icon="EXPORT")
        layout.separator()
        layout.operator("bim.delete_numbering_preset", text="Delete Preset", icon="TRASH")
        layout.operator("bim.clear_numbering_presets", icon="X")


class NumberingDialog(bpy.types.Operator):
    bl_idname = "bim.numbering_dialog"
    bl_label = "IFC Numbering"
    bl_description = "Number IFC elements in the current selection or an explicitly chosen scope"

    @classmethod
    def poll(cls, context):
        return bool(tool.Ifc.get()) and context.mode == "OBJECT"

    def invoke(self, context, event):
        prop.begin_dialog(context)
        return context.window_manager.invoke_popup(self, width=660)

    def execute(self, context):
        # Blender only draws operator popups for operators with an execute callback.
        return {"CANCELLED"}

    def cancel(self, context):
        prop.end_dialog(context)

    def draw(self, context):
        layout = self.layout
        state = context.window_manager.BIMNumberingDraft
        model = tool.Ifc.get()
        if not model or state.dialog_model != str(id(model)):
            layout.label(text="Reopen Numbering with the desired IFC project.", icon="INFO")
            return
        if state.dialog_result:
            layout.label(text=state.dialog_result, icon="CHECKMARK")
            layout.label(text="Press Esc to close, then Ctrl+Z in the 3D Viewport to undo.")
            return

        layout.label(text="IFC Numbering")
        self.draw_presets(layout.box(), state)
        layout.row(align=True).prop(state, "dialog_page", expand=True)
        layout.separator()
        if state.dialog_page == "ELEMENTS":
            self.draw_scope(layout, state)
        elif state.dialog_page == "NUMBERING":
            self.draw_numbering(layout, state, model)
        else:
            layout.row(align=True).prop(state, "dialog_action", expand=True)
            self.draw_storage(layout, state)
            self.draw_review(layout, state)

    @classmethod
    def draw_numbering(cls, layout, state, model):
        order = layout.box()
        order.label(text="Spatial Order")
        order.prop(state, "axis_order")
        order.prop(state, "location_type")
        grid = order.split(factor=0.14, align=True)
        axes = grid.column(align=True)
        values = grid.split(factor=0.5, align=True)
        directions = values.column(align=True)
        tolerances = values.column(align=True)
        axes.label(text="Axis")
        directions.label(text="Direction")
        tolerances.label(text="Tolerance (mm)")
        for index, axis in enumerate("xyz"):
            axes.label(text=axis.upper())
            directions.prop(state, f"{axis}_direction", text="")
            tolerances.prop(state, "precision", index=index, text="")
        order.label(text="Tolerance groups nearby positions.")
        order.label(text="The next axis sorts within each group.")

        counters = layout.box()
        counters.label(text="Counters")
        cls.draw_counters(counters, state, model)

        number_format = layout.box()
        number_format.label(text="Number Format")
        number_format.prop(state, "format", text="")
        number_format.label(text="{E} Overall   {T} Class   {S} Storey")
        cls.draw_example(number_format, state)

    @staticmethod
    def draw_review(layout, state):
        review = layout.box()
        if state.preview_error:
            review.label(text=state.preview_error, icon="ERROR")
            return
        review.label(text=state.review_summary)
        clear = state.dialog_action == "CLEAR"
        warnings = json.loads(state.review_warnings)
        for warning in warnings[:3]:
            review.label(text=warning, icon="ERROR")
        if len(warnings) > 3:
            review.label(text=f"{len(warnings) - 3} more warnings will appear in the operator report.")
        if not state.review_rows:
            return

        change_columns(review, "IFC Element", "Destination", "Before", "After")
        review.template_list(
            "BIM_UL_numbering_review", "", state, "review_rows", state, "review_index", rows=7, maxrows=7
        )
        review.operator_context = "EXEC_DEFAULT"
        if clear:
            review.operator("bim.remove_numbers", text="Clear Numbers", icon="X").use_dialog = True
        else:
            review.operator("bim.assign_numbers", text="Assign Numbers", icon="SORTALPHA").use_dialog = True

    @staticmethod
    def draw_scope(layout, state):
        selection = layout.box()
        selection.label(text="Elements to Number")
        flags = selection.row(align=True)
        flags.prop(state, "selected_toggle", text=f"Opening Selection ({len(prop.opening_selection(state))})")
        flags.prop(state, "visible_toggle")
        flags.prop(state, "structural_only")
        selection.prop(state, "parent_choice")
        if state.parent_choice == "Other":
            selection.prop(state, "parent_type", text="")

        classes = layout.box()
        classes.label(text="IFC Classes")
        if state.preview_error:
            classes.label(text=state.preview_error, icon="ERROR")
            return

        selected = set(prop.selected_class_names(state))
        all_classes = "All" in selected
        total = sum(row.count for row in state.class_rows)
        eligible = total if all_classes else sum(row.count for row in state.class_rows if row.name in selected)
        classes.label(text=f"{eligible} eligible IFC elements")
        row = classes.row(align=True)
        row.operator("bim.toggle_numbering_class", text=f"All ({total})", depress=all_classes).ifc_class = "All"
        row.operator("bim.toggle_numbering_class", text="None", depress=not selected).ifc_class = ""
        if state.class_rows:
            classes.prop(state, "class_filter", text="", icon="VIEWZOOM", placeholder="Find IFC Classes")
            classes.template_list(
                "BIM_UL_numbering_classes", "", state, "class_rows", state, "class_index", rows=6, maxrows=6
            )

    @staticmethod
    def draw_counters(counters, state, model):
        for key, label, token in COUNTERS:
            row = counters.split(factor=0.18, align=True)
            row.label(text=f"{token} {label}")
            controls = row.split(factor=0.56, align=True)
            system_field = f"{key}_numbering"
            start_field = f"initial_{key}_number"
            controls.prop(state, system_field, text="")
            system = getattr(state, system_field)
            if system in ("number", "custom"):
                controls.prop(state, start_field, text="Start")
                continue
            start = controls.row(align=True)
            start.operator_context = "INVOKE_DEFAULT"
            previous = start.operator("bim.edit_numbering_start", text="", icon="TRIA_LEFT")
            previous.counter, previous.step = key, -1
            edit = start.operator(
                "bim.edit_numbering_start", text=f"Start: {_counter_start_text(getattr(state, start_field), system)}"
            )
            edit.counter = key
            following = start.operator("bim.edit_numbering_start", text="", icon="TRIA_RIGHT")
            following.counter, following.step = key, 1
        if state.storey_numbering == "custom":
            NumberingDialog.draw_storeys(counters, state, model)

    @staticmethod
    def draw_storeys(counters, state, model):
        table = counters.box()
        defaults = numbering.get_storey_indices(model, {})
        if not defaults:
            table.label(text="No building storeys in this project.", icon="INFO")
            return
        overrides = numbering_storage.read_storey_overrides(model)
        table.operator_context = "INVOKE_DEFAULT"
        header = table.split(factor=0.56)
        header.label(text="Building Storey")
        header.label(text="Index")
        for step_id in defaults:
            storey = model.by_id(step_id)
            index = overrides.values.get(step_id, defaults[step_id])
            has_override = step_id in overrides.values or step_id in overrides.invalid_ids
            row = table.split(factor=0.56, align=True)
            row.label(text=f"{storey.Name or 'Unnamed Storey'} (#{step_id})")
            controls = row.row(align=True)
            status = "Custom" if has_override else "Auto"
            label = "Invalid" if step_id in overrides.invalid_ids else f"{index} · {status}"
            edit = controls.operator("bim.set_numbering_storey_override", text=label)
            edit.storey_id, edit.storey_guid = step_id, storey.GlobalId
            reset = controls.row(align=True)
            reset.enabled = has_override
            action = reset.operator("bim.set_numbering_storey_override", text="", icon="LOOP_BACK")
            action.storey_id, action.storey_guid, action.reset = step_id, storey.GlobalId, True
        if state.initial_storey_number:
            table.label(text="{S} adds the start value to each index.")

    @staticmethod
    def draw_example(layout, state):
        try:
            settings = prop.read_settings(state)
            ifc_class = next((name for name in settings.selected_types if name != "All"), settings.parent_type)
            example = NumberingItem(1, None, ifc_class, (0, 0, 0), (0, 0, 0), 0)
            layout.label(text="Example: " + plan_numbers((example,), settings.options).assignments[0][1])
        except ValueError as error:
            layout.label(text=str(error), icon="ERROR")

    @staticmethod
    def draw_storage(layout, state):
        output = layout.box()
        output.label(text="IFC Storage")
        output.prop(state, "save_type")
        if state.save_type == "Attribute":
            output.prop(state, "attribute_choice")
            if state.attribute_choice == "Other":
                output.prop(state, "attribute_name", text="")
        else:
            output.prop(state, "pset_name")
            if state.pset_name in ("Custom Pset", "Custom"):
                output.prop(state, "custom_pset_name")
            output.prop(state, "property_name")
        if state.dialog_action == "ASSIGN":
            output.prop(state, "remove_toggle")
        output.prop(state, "check_duplicates_toggle")

    @staticmethod
    def draw_presets(presets, state):
        row = presets.row(align=True)
        row.menu("BIM_MT_numbering_presets", text="Load Preset")
        row.prop(state, "preset_name", text="", placeholder="Preset Name")
        row.operator("bim.save_numbering_preset", text="Save", icon="FILE_TICK")
        row.menu("BIM_MT_numbering_preset_actions", text="", icon="DOWNARROW_HLT")


def draw_object_menu(menu, context):
    if NumberingDialog.poll(context):
        row = menu.layout.row()
        row.operator_context = "INVOKE_DEFAULT"
        row.operator(NumberingDialog.bl_idname, text="IFC Numbering…", icon="PLUGIN")
