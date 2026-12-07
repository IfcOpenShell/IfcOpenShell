# This file was generated with the assistance of an AI coding tool.
import json
from collections import Counter
from dataclasses import dataclass
from time import perf_counter

import bpy
import ifcopenshell.util.element
import ifcopenshell.util.selector
from lark.exceptions import LarkError

import bonsai.tool as tool
from bonsai.bim.module.drawing.data import ElementValuesData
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


def _value_part(state, index):
    if 0 <= index < len(state.variables):
        variable = state.variables[index]
        if parse_syntax(variable.syntax)[0] == "value":
            return variable
    return None


class EditNumberingValueFormat(bpy.types.Operator, prop.NumberingValueFormat):
    bl_idname = "bim.edit_numbering_value_format"
    bl_label = "Value Format"
    bl_description = "Format text or round decimal values returned by this query"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(min=0, options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        state = prop.get_properties(context)
        variable = _value_part(state, self.index)
        if variable is None:
            return {"CANCELLED"}
        try:
            self._value_types = numbering.get_value_format_types(prop.scope_entities(state, context), variable.syntax)
        except ValueError as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        self._source_variable = variable
        for field in prop.VALUE_FORMAT_FIELDS:
            setattr(self, field, getattr(variable, field))
        return context.window_manager.invoke_props_dialog(self, width=420)

    def check(self, context):
        return True

    def draw(self, context):
        layout = self.layout
        if not self._value_types:
            layout.label(text="No text or decimal values for this query in scope.", icon="INFO")
        if "text" in self._value_types:
            text = layout.box()
            text.label(text="Text values")
            text.prop(self, "text_format")
            text.prop(self, "text_slice")
            if self.text_slice != "full":
                bounds = text.row(align=True)
                bounds.prop(self, "text_start")
                if self.text_slice == "range":
                    bounds.prop(self, "text_end")
            text.prop(self, "keep_uppercase_letters")
        if "decimal" in self._value_types:
            decimal = layout.box()
            decimal.label(text="Decimal values")
            decimal.prop(self, "round_to")

    def execute(self, context):
        variable = getattr(self, "_source_variable", None)
        if variable is None:
            variable = _value_part(prop.get_properties(context), self.index)
        if variable is None:
            return {"CANCELLED"}
        if self.text_slice == "range" and self.text_end < self.text_start:
            self.report({"ERROR"}, "Through must be at least From.")
            return {"CANCELLED"}
        for field in prop.VALUE_FORMAT_FIELDS:
            setattr(variable, field, getattr(self, field))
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


@dataclass(frozen=True)
class _ValueSuggestion:
    syntax: str
    label: str
    description: str
    character_range: tuple[int, int | None] | None = None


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
CLASS_SUGGESTIONS = (
    _ValueSuggestion("class", "First letter of the IFC class", "Keep only character 4, such as W in IfcWall", (4, 4)),
    _ValueSuggestion(
        "class",
        "IFC class without the Ifc prefix",
        "Keep characters from position 4, such as Wall in IfcWall",
        (4, None),
    ),
)
PRIMARY_VALUE_ORDER = {"Name": 0, "Tag": 1, "class": 2}


def _selector_query(element, key: str, invalid_syntax: set[str]) -> str | None:
    """A query for key that the selector parses, quoting names such as Revit's 'Door:30" x 80":1.id'."""
    failed = object()

    def read(query):
        if query in invalid_syntax:
            return failed
        try:
            return ifcopenshell.util.selector.get_element_value(element, query)
        except LarkError:
            invalid_syntax.add(query)
        except Exception:
            pass  # A valid expression can fail on a particular element.
        return failed

    if read(key) is not failed:
        return key
    quote = lambda text: '"' + text.replace('"', '\\"') + '"'
    for position in [i for i, char in enumerate(key) if char == "."][::-1]:
        query = f"{quote(key[:position])}.{quote(key[position + 1 :])}"
        value = read(query)
        if value is not failed and value is not None:
            if isinstance(value, (list, tuple)) and all(item is None for item in value):
                continue
            return query
    return None


def _value_suggestions(entities, *, incremental=False):
    for query, description in COUNTER_SUGGESTIONS[:3]:
        yield _ValueSuggestion(query, f"Counter · {query}", description)
    yield from CLASS_SUGGESTIONS

    counts = Counter()
    categories = {}
    normalized = {}
    invalid_syntax = set()
    for entity in entities:
        seen = set()
        for category, keys in ElementValuesData.get_available_element_value_keys(entity).items():
            for key, _ in keys:
                if key not in normalized:
                    query = _selector_query(entity, key, invalid_syntax)
                    if query is None:
                        continue
                    normalized[key] = query
                query = normalized[key]
                seen.add(query)
                categories.setdefault(query, category)
        material = ifcopenshell.util.element.get_material(entity, should_skip_usage=True)
        if isinstance(getattr(material, "TotalThickness", None), float):
            seen.add("material.TotalThickness")
            categories.setdefault("material.TotalThickness", "Material")
        counts.update(seen)
        if incremental:
            yield None

    total = len(entities)

    def suggestion(query):
        return _ValueSuggestion(
            query, f"{query} · {counts[query]}/{total}", f"{categories[query]} value in the numbering scope"
        )

    shared = (query for query, count in counts.items() if count == total)
    for query in sorted(shared, key=lambda query: (PRIMARY_VALUE_ORDER.get(query, 3), query.casefold())):
        yield suggestion(query)
    for query, description in COUNTER_SUGGESTIONS[3:]:
        yield _ValueSuggestion(query, f"Counter · {query}", description)
    partial = (query for query, count in counts.items() if count < total)
    for query in sorted(partial, key=lambda query: (-counts[query], query.casefold())):
        yield suggestion(query)


_value_suggestions_cache: tuple | None = None


def clear_value_suggestions():
    global _value_suggestions_cache
    _value_suggestions_cache = None


def _matches_suggestion(suggestion, terms):
    text = f"{suggestion.label} {suggestion.syntax}".casefold()
    return all(term in text for term in terms)


class BIM_UL_numbering_values(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        layout.label(text=item.label)

    def draw_filter(self, context, layout):
        # The picker already has its own search field.
        pass

    def filter_items(self, context, data, property):
        terms = data.query.casefold().split()
        if not terms:
            return [], []
        return [
            self.bitflag_filter_item if _matches_suggestion(item, terms) else 0 for item in getattr(data, property)
        ], []


class PickNumberingValue(bpy.types.Operator):
    bl_idname = "bim.pick_numbering_value"
    bl_label = "Pick Element Value"
    bl_description = "Search counters and IFC values across the numbering scope"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(min=0, options={"HIDDEN", "SKIP_SAVE"})
    draft_model: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    query: bpy.props.StringProperty(name="Search", options={"TEXTEDIT_UPDATE", "SKIP_SAVE"})
    suggestions: bpy.props.CollectionProperty(type=prop.NumberingValueSuggestionRow, options={"SKIP_SAVE"})
    suggestion_index: bpy.props.IntProperty(min=0, options={"SKIP_SAVE"})

    def _set_suggestions(self, suggestions):
        current = self._suggestions[self.suggestion_index] if self.suggestion_index < len(self._suggestions) else None
        self._suggestions = suggestions
        self.suggestions.clear()
        for suggestion in suggestions:
            item = self.suggestions.add()
            item.label = suggestion.label
            item.syntax = suggestion.syntax
            item.description = suggestion.description
        self.suggestion_index = suggestions.index(current) if current in suggestions else 0

    def invoke(self, context, event):
        state = prop.get_properties(context)
        window = context.window
        if window is None or self.index >= len(state.variables):
            return {"CANCELLED"}
        self.draft_model = state.dialog_model
        self._cache_key = prop.dialog_scope_key(state, context)
        cached = _value_suggestions_cache
        self._suggestions = ()
        self.query = ""
        self._scan = None
        self._popup_region = None
        self._discovered = []
        self._loading = not (cached and self._cache_key == cached[0])
        self._set_suggestions(tuple(_value_suggestions(())) if self._loading else cached[1])
        result = context.window_manager.invoke_props_dialog(self, width=480, confirm_text="Use Value")
        if self._loading and result == {"RUNNING_MODAL"}:
            bpy.app.timers.register(lambda: self._load_slice(window), first_interval=0.02)
        return result

    def _load_slice(self, window):
        global _value_suggestions_cache
        context = bpy.context
        if not self._loading or window not in context.window_manager.windows[:]:
            return None
        with context.temp_override(window=window):
            state = prop.get_properties(context)
            if state.dialog_model != self.draft_model:
                self._loading = False
                return None
            if self._scan is None:
                self._scan = _value_suggestions(prop.scope_entities(state, context), incremental=True)
            deadline = perf_counter() + 0.008
            while perf_counter() < deadline:
                try:
                    suggestion = next(self._scan)
                except StopIteration:
                    suggestions = tuple(self._discovered)
                    self._set_suggestions(suggestions)
                    if self._cache_key is not None:
                        _value_suggestions_cache = self._cache_key, suggestions
                    self._loading = False
                    self._scan = None
                    if self._popup_region:
                        self._popup_region.tag_refresh_ui()
                        self._popup_region.tag_redraw()
                    return None
                if suggestion is not None:
                    self._discovered.append(suggestion)
        return 0.001

    def draw(self, context):
        self._popup_region = context.region_popup
        layout = self.layout
        search = layout.row()
        search.activate_init = True
        search.prop(self, "query", text="", icon="VIEWZOOM", placeholder="Find IFC Values or Counters")
        layout.template_list(
            "BIM_UL_numbering_values",
            "",
            self,
            "suggestions",
            self,
            "suggestion_index",
            item_dyntip_propname="description",
            rows=8,
        )
        if self._loading:
            layout.label(text="Loading IFC values…", icon="TIME")

    def check(self, context):
        return True

    def cancel(self, context):
        self._loading = False

    def execute(self, context):
        self._loading = False
        state = prop.get_properties(context)
        if self.index >= len(state.variables) or self.draft_model != state.dialog_model:
            return {"CANCELLED"}
        terms = self.query.casefold().split()
        suggestion = (
            self._suggestions[self.suggestion_index] if self.suggestion_index < len(self._suggestions) else None
        )
        if suggestion is None or not _matches_suggestion(suggestion, terms):
            suggestion = next((item for item in self._suggestions if _matches_suggestion(item, terms)), None)
        if suggestion is None:
            return {"CANCELLED"}
        row = state.variables[self.index]
        row.syntax = suggestion.syntax
        if suggestion.character_range is not None:
            start, end = suggestion.character_range
            row.text_start = start
            row.text_end = start if end is None else end
            row.text_slice = "to_end" if end is None else "range"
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
        classes = set(prop.selected_class_names(state))
        if "All" in classes:
            classes = {row.name for row in state.class_rows}
        classes.symmetric_difference_update({self.ifc_class})
        state.selected_types = ", ".join(sorted(classes))
        return {"FINISHED"}


class BIM_UL_numbering_classes(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        classes = prop.selected_class_names(data)
        checked = "All" in classes or item.name in classes
        row = layout.row()
        row.operator(
            "bim.toggle_numbering_class",
            text=item.name,
            icon="CHECKBOX_HLT" if checked else "CHECKBOX_DEHLT",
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

    if state.save_type == "Attribute":
        prop.refresh_review_attributes(state, context)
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
            review.operator("bim.assign_numbers", text="Assign Numbers", icon="LINENUMBERS_ON").use_dialog = True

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
        """Move, query, format, start, before, after and removal cells."""
        row = layout.split(factor=0.08, align=True)
        move = row.row(align=True)
        rest = row.split(factor=0.37, align=True)
        syntax = rest.row(align=True)
        rest = rest.split(factor=0.28, align=True)
        style = rest.row(align=True)
        rest = rest.split(factor=0.24, align=True)
        start = rest.row(align=True)
        rest = rest.split(factor=0.44, align=True)
        before = rest.row(align=True)
        rest = rest.split(factor=0.78, align=True)
        return move, syntax, style, start, before, rest.row(align=True), rest.row(align=True)

    @classmethod
    def draw_variables(cls, layout, state, model):
        rows = state.variables if state.variables_seeded else ()
        for column, text in zip(cls._columns(layout), ("", "Syntax", "Format", "Start", "Prefix", "Suffix", "")):
            column.label(text=text)
        if not state.variables_seeded:
            layout.label(text="Default parts: class initial and a counter per class")
        uses_storeys = not state.variables_seeded
        for index, row in enumerate(rows):
            move, syntax, style, start, before, after, actions = cls._columns(layout)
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
            if kind == "text":
                style.label(text="Literal text")
                start.label(text="")
            elif kind == "value":
                style.operator_context = "INVOKE_DEFAULT"
                labels = {identifier: label for identifier, label, _ in prop.TEXT_FORMAT_ITEMS}
                has_format = bool(
                    row.round_to
                    or row.text_slice != "full"
                    or row.text_format != "original"
                    or row.keep_uppercase_letters
                )
                label = labels.get(row.text_format, "Format")
                if row.keep_uppercase_letters:
                    label = "Uppercase letters"
                elif row.text_format == "original":
                    if row.text_slice == "range":
                        label = f"Char {row.text_start}"
                        if row.text_start != row.text_end:
                            label = f"Chars {row.text_start}–{row.text_end}"
                    elif row.text_slice == "to_end":
                        label = f"From char {row.text_start}"
                    elif row.round_to:
                        label = "Rounded"
                style.operator(
                    "bim.edit_numbering_value_format",
                    text=label,
                    icon="PREFERENCES",
                    depress=has_format,
                ).index = index
                start.label(text="")
            else:
                style.prop(row, "style", text="")
                if row.style in ("lower_letter", "upper_letter", "number_ext"):
                    start.operator_context = "INVOKE_DEFAULT"
                    edit = start.operator("bim.edit_numbering_start", text=_counter_start_text(row.start, row.style))
                    edit.index = index
                else:
                    start.prop(row, "start", text="")
            before.prop(row, "prefix", text="")
            after.prop(row, "suffix", text="")
            actions.operator("bim.remove_numbering_variable", text="", icon="X", emboss=False).index = index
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
        needs_storeys = ("ordinal", "storey") in settings.options.required_queries()
        overrides = numbering_storage.read_storey_overrides(model).values if model and needs_storeys else None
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
            output.prop(state, "pset_choice")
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
