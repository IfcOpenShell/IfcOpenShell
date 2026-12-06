# This file was generated with the assistance of an AI coding tool.
import json

import bpy
import ifcopenshell.util.selector

import bonsai.tool as tool
from bonsai.bim.module.drawing.data import ElementValuesData
from bonsai.bim.prop import StrProperty
from bonsai.core.numbering import NumberingItem, format_counter, parse_syntax, plan_numbers
from bonsai.core.numbering_settings import NumberingSettings, encode_settings
from bonsai.tool import numbering, numbering_storage

from . import operator, prop

_example_cache: dict = {}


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

    index: bpy.props.IntProperty(min=0, options={"HIDDEN"})
    step: bpy.props.IntProperty(min=-1, max=1, options={"HIDDEN"})
    value: bpy.props.StringProperty(name="Start", maxlen=32)

    def invoke(self, context, event):
        if self.step:
            return self.execute(context)
        variable = prop.get_properties(context).variables[self.index]
        self.value = _counter_start_text(variable.start, variable.style)
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        variable = prop.get_properties(context).variables[self.index]
        try:
            if self.step:
                start = variable.start + self.step
            else:
                start = _parse_counter_start(self.value, variable.style)
            if not -(2**31) <= start < 2**31:
                raise ValueError("Start value is out of range.")
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        variable.start = start
        return {"FINISHED"}


class AddNumberingVariable(bpy.types.Operator):
    bl_idname = "bim.add_numbering_variable"
    bl_label = "Add Numbering Variable"
    bl_description = "Add a part to the end of the number"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        state = prop.get_properties(context)
        if not state.variables_seeded:
            prop.write_variables(state, prop.read_variables(state))
        state.variables.add()
        return {"FINISHED"}


class MoveNumberingVariable(bpy.types.Operator):
    bl_idname = "bim.move_numbering_variable"
    bl_label = "Move Numbering Variable"
    bl_description = "Move this part earlier or later in the number"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(min=0, options={"SKIP_SAVE"})
    step: bpy.props.IntProperty(min=-1, max=1, default=1, options={"SKIP_SAVE"})

    def execute(self, context):
        state = prop.get_properties(context)
        target = self.index + self.step
        if not state.variables_seeded or self.step == 0 or not 0 <= target < len(state.variables):
            return {"CANCELLED"}
        state.variables.move(self.index, target)
        return {"FINISHED"}


def _sample_object(context, state):
    """The first opening-selection object with IFC data, else the active object, for value suggestions."""
    names = prop.opening_selection(state) if state.dialog_model else frozenset()
    candidates = [bpy.data.objects.get(name) for name in sorted(names)] + [context.active_object]
    return next((obj for obj in candidates if obj and tool.Ifc.get_entity(obj)), None)


COUNTER_SUGGESTIONS = (
    ("count", "counts through all objects in spatial order"),
    ("count(class)", "counts within each IFC class"),
    ("count(type)", "counts within each type"),
    ("count(storey)", "counts within each storey"),
    ("count(space)", "counts within each space"),
    ("class.count", "numbers each IFC class 1, 2, 3"),
    ("type.count", "numbers each type 1, 2, 3"),
    ("storey.count", "the storey index by elevation"),
    ("space.count", "numbers each space 1, 2, 3"),
)


def _selector_query(element, key: str) -> str | None:
    """A query for key that the selector parses, quoting names such as Revit's 'Door:30" x 80":1.id'."""

    def parses(query):
        try:
            ifcopenshell.util.selector.get_element_value(element, query)
            return True
        except Exception:  # Lark errors for names the selector grammar cannot read unquoted.
            return False

    if parses(key):
        return key
    quote = lambda text: '"' + text.replace('"', '\\"') + '"'
    for position in [i for i, char in enumerate(key) if char == "."][::-1]:
        query = f"{quote(key[:position])}.{quote(key[position + 1 :])}"
        if not parses(query):
            continue
        value = ifcopenshell.util.selector.get_element_value(element, query)
        if value is not None and not (isinstance(value, (list, tuple)) and all(v is None for v in value)):
            return query
    return None


class PickNumberingValue(bpy.types.Operator):
    bl_idname = "bim.pick_numbering_value"
    bl_label = "Pick Element Value"
    bl_description = "Choose a selector query from the values of an element in the opening selection"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(min=0, options={"HIDDEN"})
    source: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    selected: bpy.props.StringProperty(name="Value", options={"SKIP_SAVE"})
    keys: bpy.props.CollectionProperty(type=StrProperty, options={"SKIP_SAVE"})
    labels: bpy.props.CollectionProperty(type=StrProperty, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        obj = _sample_object(context, prop.get_properties(context))
        if obj is None:
            self.report({"WARNING"}, "Select an IFC object to see its values.")
            return {"CANCELLED"}
        self.source = obj.name
        self.keys.clear()
        self.labels.clear()
        element = tool.Ifc.get_entity(obj)
        for query, description in COUNTER_SUGGESTIONS:
            self.keys.add().name = query
            self.labels.add().name = f"Counters › {query}: {description}"
        for category, keys in ElementValuesData.get_available_element_value_keys(element).items():
            for key, description in keys:
                if query := _selector_query(element, key):
                    self.keys.add().name = query
                    self.labels.add().name = f"{category} › {description}"
        # The element values panel lists layer thicknesses but not the set's derived total.
        thickness = ifcopenshell.util.selector.get_element_value(element, "material.TotalThickness")
        if isinstance(thickness, float):
            self.keys.add().name = "material.TotalThickness"
            self.labels.add().name = f"Material › Total Thickness: {thickness:g}"
        return context.window_manager.invoke_props_dialog(self, width=520)

    def draw(self, context):
        self.layout.label(text=f"Values of {self.source}", icon="OBJECT_DATA")
        self.layout.prop_search(self, "selected", self, "labels", text="")

    def execute(self, context):
        labels = [label.name for label in self.labels]
        if self.selected not in labels:
            return {"CANCELLED"}
        row = prop.get_properties(context).variables[self.index]
        row.syntax = self.keys[labels.index(self.selected)].name
        return {"FINISHED"}


class RemoveNumberingVariable(bpy.types.Operator):
    bl_idname = "bim.remove_numbering_variable"
    bl_label = "Remove Numbering Variable"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(min=0)

    def execute(self, context):
        state = prop.get_properties(context)
        if not state.variables_seeded:
            prop.write_variables(state, prop.read_variables(state))
        state.variables.remove(self.index)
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
    bl_label = "IFC Naming and Numbering"
    bl_description = "Number IFC elements in the current selection or an explicitly chosen scope"

    @classmethod
    def poll(cls, context):
        return bool(tool.Ifc.get()) and context.mode == "OBJECT"

    # Set when opened from an attribute or property field, to number into that field.
    save_type: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    attribute_name: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    pset_name: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    property_name: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        draft = prop.begin_dialog(context)
        if self.save_type == "Attribute":
            draft.save_type, draft.attribute_name = "Attribute", self.attribute_name
        elif self.save_type == "Pset":
            draft.save_type, draft.pset_name, draft.property_name = "Pset", self.pset_name, self.property_name
        if self.save_type:
            draft.dialog_page = "NUMBERING"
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
            layout.label(text="Reopen Naming and Numbering with the desired IFC project.", icon="INFO")
            return
        if state.dialog_result:
            layout.label(text=state.dialog_result, icon="CHECKMARK")
            layout.label(text="Press Esc to close, then Ctrl+Z in the 3D Viewport to undo.")
            return

        layout.label(text="IFC Naming and Numbering")
        self.draw_presets(layout.box(), state)
        layout.row(align=True).prop(state, "dialog_page", expand=True)
        layout.separator()
        if state.dialog_page == "ELEMENTS":
            self.draw_scope(layout, state)
        elif state.dialog_page == "NUMBERING":
            self.draw_numbering(layout, state, model, context)
        else:
            layout.row(align=True).prop(state, "dialog_action", expand=True)
            self.draw_storage(layout, state)
            self.draw_review(layout, state)

    @classmethod
    def draw_numbering(cls, layout, state, model, context):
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

        variables = layout.box()
        variables.label(text="Number Parts (joined top to bottom)")
        cls.draw_variables(variables, state, model)
        cls.draw_example(variables, state, context)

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
    def _columns(layout):
        """Move, Syntax, Format, Start, Prefix, Suffix and remove cells of one table row."""
        row = layout.split(factor=0.08, align=True)
        move = row.row(align=True)
        rest = row.split(factor=0.36, align=True)
        syntax = rest.row(align=True)
        rest = rest.split(factor=0.3, align=True)
        style = rest.row(align=True)
        rest = rest.split(factor=0.38, align=True)
        start = rest.row(align=True)
        rest = rest.split(factor=0.42, align=True)
        prefix = rest.row(align=True)
        rest = rest.split(factor=0.8, align=True)
        return move, syntax, style, start, prefix, rest.row(align=True), rest.row(align=True)

    @classmethod
    def draw_variables(cls, layout, state, model):
        rows = state.variables if state.variables_seeded else ()
        for column, text in zip(cls._columns(layout), ("", "Syntax", "Format", "Start", "Prefix", "Suffix", "")):
            column.label(text=text)
        if not state.variables_seeded:
            layout.label(text="Default parts: substr({{class}}, 3, 4), count(class)")
        uses_storeys = not state.variables_seeded
        for index, row in enumerate(rows):
            move, syntax, style, start, prefix, suffix, remove = cls._columns(layout)
            up = move.row(align=True)
            up.enabled = index > 0
            action = up.operator("bim.move_numbering_variable", text="", icon="TRIA_UP")
            action.index, action.step = index, -1
            down = move.row(align=True)
            down.enabled = index < len(rows) - 1
            action = down.operator("bim.move_numbering_variable", text="", icon="TRIA_DOWN")
            action.index, action.step = index, 1
            syntax.prop(row, "syntax", text="")
            syntax.operator_context = "INVOKE_DEFAULT"
            syntax.operator("bim.pick_numbering_value", text="", icon="VIEWZOOM").index = index
            kind, query = parse_syntax(row.syntax)
            uses_storeys |= (kind, query) == ("ordinal", "storey")
            if kind in ("text", "value"):
                # Values are formatted in the syntax itself, for example upper({{space.Name}}).
                style.label(text="")
                start.label(text="")
            else:
                style.prop(row, "style", text="")
                if row.style in ("lower_letter", "upper_letter", "number_ext"):
                    start.operator_context = "INVOKE_DEFAULT"
                    edit = start.operator("bim.edit_numbering_start", text=_counter_start_text(row.start, row.style))
                    edit.index = index
                else:
                    start.prop(row, "start", text="")
            prefix.prop(row, "prefix", text="")
            suffix.prop(row, "suffix", text="")
            remove.operator("bim.remove_numbering_variable", text="", icon="X", emboss=False).index = index
        layout.operator("bim.add_numbering_variable", text="Add Part", icon="ADD")
        if uses_storeys:
            row = layout.row()
            row.prop(state, "show_storeys", icon="TRIA_DOWN" if state.show_storeys else "TRIA_RIGHT", emboss=False)
            if state.show_storeys:
                NumberingDialog.draw_storeys(layout, state, model)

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
        table.label(text="storey.count adds the start value of its variable to each index.")

    @staticmethod
    def draw_example(layout, state, context):
        try:
            settings = prop.read_settings(state)
            key = (encode_settings(settings), state.dialog_selection, state.dialog_model)
            if _example_cache.get("key") != key:
                _example_cache.clear()
                numbers, empty = NumberingDialog.example_numbers(context, state, settings)
                _example_cache.update(key=key, numbers=numbers, empty=empty)
            numbers = _example_cache["numbers"]
            column = layout.column(align=True)
            column.label(text="Examples:")
            for number in numbers:
                column.label(text=number)
            if len(numbers) == 3:
                column.label(text="…")
            for syntax in _example_cache["empty"]:
                layout.label(text=f"No element in scope has a value for {syntax}", icon="INFO")
        except (ValueError, RuntimeError) as error:
            layout.label(text=str(error), icon="ERROR")

    @staticmethod
    def example_numbers(context, state, settings):
        """The first three numbers of the actual scope, or of three stand-in elements if it is empty,
        and the syntax of value parts that are empty on every element in scope."""
        model = tool.Ifc.get()
        overrides = numbering_storage.read_storey_overrides(model).values if model else None
        items = numbering.collect_scope(
            context, settings, storey_overrides=overrides, selected_names=prop.opening_selection(state)
        ).items
        empty = []
        for variable in settings.options.variables:
            kind, query = parse_syntax(variable.syntax)
            if items and kind == "value" and not any(item.value(kind, query) for item in items):
                empty.append(variable.syntax.strip())
        if not items:
            ifc_class = next((name for name in settings.selected_types if name != "All"), settings.parent_type)
            items = tuple(NumberingItem(i, None, ifc_class, (i, 0, 0), (0, 0, 0)) for i in range(1, 4))
        return [number for _, number in plan_numbers(items, settings.options).assignments[:3]], empty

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
        row.operator(NumberingDialog.bl_idname, text="IFC Naming and Numbering…", icon="PLUGIN")
