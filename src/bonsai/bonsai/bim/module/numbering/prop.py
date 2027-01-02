# This file was generated with the assistance of an AI coding tool.
import json

import bpy
import ifcopenshell.util.element
import ifcopenshell.util.pset

import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from bonsai.core.numbering import DEFAULT_VARIABLES
from bonsai.core.numbering_settings import (
    TEMPLATE_VARIABLE_FIELDS,
    VARIABLE_FIELDS,
    NumberingSettings,
    decode_settings,
    encode_settings,
    migrate_class_slice,
)
from bonsai.tool import numbering, numbering_storage

STYLE_ITEMS = (
    ("number", "1, 2, 3", "Counters: decimal numbers"),
    ("number_ext", "01, 02, 03", "Counters: pad with leading zeroes to match the range"),
    ("lower_letter", "a, b, c", "Counters: continue with aa, ab and so on after z"),
    ("upper_letter", "A, B, C", "Counters: continue with AA, AB and so on after Z"),
)
DIRECTIONS = (("1", "Ascending", ""), ("-1", "Descending", ""))
AXES = tuple((axes, "/".join(axes), "") for axes in ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"))
PARENT_CHOICES = (
    ("IfcElement", "IfcElement", "Building elements such as doors and walls"),
    ("IfcProduct", "IfcProduct", "Products including building elements and spatial objects"),
    ("IfcGridAxis", "IfcGridAxis", "Grid axes"),
    ("Other", "Other IFC Class", "Enter a parent IFC class"),
)
OTHER_ATTRIBUTE = ("Other", "Other IFC Attribute", "Enter an IFC attribute name")
COMMON_PSET_LABEL = "Common Pset per class"
# Blender needs the enum item strings kept alive between calls, so the last list is cached here.
_attribute_items_cache: dict = {"key": None, "items": []}
_review_attribute_items: dict[int, tuple[str, list]] = {}
_storage_suggestions: dict[str, tuple[tuple, list[tuple[str, str]]]] = {}


def _choice_index(items, value):
    return next((index for index, (identifier, _, _) in enumerate(items) if identifier == value), len(items) - 1)


def _get_parent(self):
    return _choice_index(PARENT_CHOICES, self.parent_type)


def _set_parent(self, index):
    new_parent = PARENT_CHOICES[index][0] if index < len(PARENT_CHOICES) - 1 else ""
    if new_parent != self.parent_type:
        if self.selected_types != "All":
            self.selected_types = ""
        self.class_filter = ""
    self.parent_type = new_parent


def refresh_dialog(state, context):
    if context is not None and state.dialog_model and state.dialog_model == str(id(tool.Ifc.get())):
        from . import ui

        ui.refresh_dialog_lists(state, context)


def dialog_scope_key(props, context) -> tuple | None:
    if context is None or not getattr(props, "dialog_model", ""):
        return None
    return (
        props.dialog_model,
        props.dialog_selection,
        props.parent_type,
        props.selected_types,
        props.selected_toggle,
        props.visible_toggle,
        props.structural_only,
        context.view_layer.as_pointer(),
        IfcStore.last_transaction,
    )


def scope_entities(props, context) -> tuple:
    if context is None or context.scene is None:
        return ()
    settings = NumberingSettings(
        parent_type=props.parent_type,
        selected_types=selected_class_names(props),
        selected_toggle=props.selected_toggle,
        visible_toggle=props.visible_toggle,
        structural_only=props.structural_only,
    )
    names = opening_selection(props) if props.dialog_model else None
    try:
        return numbering.get_scope_entities(context, settings, selected_names=names)
    except ValueError:
        return ()


def _attribute_items(self, context):
    if self.dialog_model and (review := _review_attribute_items.get(self.as_pointer())):
        if review[0] == self.dialog_model:
            return review[1]
    return _attribute_items_for_scope(self, context)


def refresh_review_attributes(state, context):
    _review_attribute_items[state.as_pointer()] = (state.dialog_model, _attribute_items_for_scope(state, context))


def _attribute_items_for_scope(self, context):
    model = tool.Ifc.get()
    classes = tuple(sorted({entity.is_a() for entity in scope_entities(self, context)})) if model else ()
    key = (model.schema_identifier if model else None, classes)
    if _attribute_items_cache["key"] != key:
        common = None
        for ifc_class in classes:
            attributes = numbering_storage.writable_text_attributes(model.schema_identifier, ifc_class)
            common = attributes if common is None else {k: v for k, v in common.items() if k in attributes}
        if common is None:
            items = [(name, name, "") for name in ("Tag", "Name", "Description")]
        else:
            items = [(name, name, f"{text_type}, on every selected object") for name, text_type in common.items()]
        _attribute_items_cache.update(key=key, items=[*items, OTHER_ATTRIBUTE])
    return _attribute_items_cache["items"]


def _get_attribute(self):
    items = _attribute_items(self, bpy.context)
    return next((i for i, item in enumerate(items) if item[0] == self.attribute_name), len(items) - 1)


def _set_attribute(self, index):
    items = _attribute_items(self, bpy.context)
    self.attribute_name = items[index][0] if index < len(items) - 1 else ""


def _existing_psets(entities) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for entity in entities:
        for name, properties in ifcopenshell.util.element.get_psets(entity, psets_only=True).items():
            result.setdefault(name, []).append(properties)
    return result


def _matches(text, value):
    return text.casefold() in value.casefold()


def _get_pset_choice(self):
    return COMMON_PSET_LABEL if self.pset_name == "Common" else self.pset_name


def _set_pset_choice(self, value):
    self.pset_name = "Common" if value == COMMON_PSET_LABEL else value


def _cached_storage_search(kind, key, get_items, text):
    cached = _storage_suggestions.get(kind)
    if key is not None and cached is not None and cached[0] == key:
        items = cached[1]
    else:
        items = get_items()
        if key is not None:
            _storage_suggestions[kind] = key, items
    return [(name, description) for name, description in items if _matches(text, name)]


def _pset_search(self, context, text):
    key = dialog_scope_key(self, context)
    return _cached_storage_search("pset", key, lambda: _pset_suggestions(self, context), text)


def _pset_suggestions(self, context):
    model = tool.Ifc.get()
    entities = scope_entities(self, context)
    total = len(entities)
    existing = _existing_psets(entities)
    templates = ifcopenshell.util.pset.get_template(model.schema_identifier) if model else None
    applicable = (
        {
            name: set(templates.get_applicable_names(name, pset_only=True))
            for name in {entity.is_a() for entity in entities}
        }
        if templates
        else {}
    )
    common = set.intersection(*applicable.values()) if applicable else set()
    unsupported_objects = {entity.is_a() for entity in entities if not entity.is_a("IfcObject")}
    baseline = {
        COMMON_PSET_LABEL: "Use the class's Common Pset, e.g. Pset_DoorCommon or Pset_WallCommon",
        "Custom Pset": "Create a set by name",
    }
    baseline.update({name: "Schema template for all classes in scope" for name in common - existing.keys()})
    ranked = [(1, name, description) for name, description in baseline.items()]
    for name, properties in existing.items():
        count = len(properties)
        description = f"Present on {count}/{total}"
        unsupported = unsupported_objects
        if templates and templates.get_by_name(name):
            unsupported = unsupported | {ifc_class for ifc_class, names in applicable.items() if name not in names}
        if unsupported:
            ranked.append((3, name, f"{description} · Not applicable to {', '.join(sorted(unsupported))}"))
        elif count < total:
            ranked.append((2, name, f"{description} · Missing sets can be created"))
        else:
            ranked.append((0, name, description))
    return [(name, description) for _, name, description in sorted(ranked)]


def _property_search(self, context, text):
    pset_name = self.custom_pset_name if self.pset_name in ("Custom Pset", "Custom") else self.pset_name
    scope = dialog_scope_key(self, context)
    key = (*scope, pset_name) if scope is not None else None
    return _cached_storage_search("property", key, lambda: _property_suggestions(self, context, pset_name), text)


def _property_suggestions(self, context, pset_name):
    entities = scope_entities(self, context)
    existing = [
        properties
        for entity in entities
        if (properties := ifcopenshell.util.element.get_pset(entity, pset_name, psets_only=True))
    ]
    values = {}
    for properties in existing:
        for name, value in properties.items():
            if name != "id":
                values.setdefault(name, []).append(value)
    model = tool.Ifc.get()
    templates = ifcopenshell.util.pset.get_template(model.schema_identifier) if model else None
    template = templates.get_by_name(pset_name) if templates else None
    fields = {field.Name: field for field in template.HasPropertyTemplates} if template else {}
    unsupported = {entity.is_a() for entity in entities if not entity.is_a("IfcObject")}
    if template:
        unsupported.update(
            name
            for name in {entity.is_a() for entity in entities}
            if pset_name not in templates.get_applicable_names(name, pset_only=True)
        )
    ranked = []
    for name in values.keys() | fields.keys():
        field = fields.get(name)
        found = values.get(name, [])
        invalid_field = field is not None and (
            not field.is_a("IfcSimplePropertyTemplate")
            or field.TemplateType != "P_SINGLEVALUE"
            or (field.PrimaryMeasureType and field.PrimaryMeasureType not in numbering_storage.TEXT_TYPES)
        )
        description = f"Present on {len(found)}/{len(entities)}"
        if unsupported:
            ranked.append((3, name, f"{description} · Set does not apply to {', '.join(sorted(unsupported))}"))
        elif invalid_field or any(value is not None and not isinstance(value, str) for value in found):
            ranked.append((3, name, f"{description} · Requires an IFC text property"))
        elif found and len(found) == len(entities):
            ranked.append((0, name, description))
        elif found:
            ranked.append((2, name, f"{description} · Missing properties can be created"))
        else:
            ranked.append((1, name, "Schema text property"))
    return [(name, description) for _, name, description in sorted(ranked)]


class NumberingClassRow(bpy.types.PropertyGroup):
    count: bpy.props.IntProperty()


TEXT_FORMAT_ITEMS = (
    ("original", "As returned", "Keep the casing returned by the query"),
    ("upper", "UPPERCASE", "Write the value in uppercase"),
    ("lower", "lowercase", "Write the value in lowercase"),
    ("title", "Title Case", "Capitalize each word in the value"),
)
VALUE_FORMAT_FIELDS = ("text_format", "text_slice", "text_start", "text_end", "round_to", "keep_uppercase_letters")


class NumberingValueFormat:
    text_format: bpy.props.EnumProperty(
        name="Casing",
        items=TEXT_FORMAT_ITEMS,
    )
    text_slice: bpy.props.EnumProperty(
        name="Text Portion",
        items=(
            ("full", "Whole Value", "Keep all characters"),
            ("range", "Character Range", "Keep characters from the first through the last position, starting at 1"),
            ("to_end", "From Character to End", "Keep the rest of the value, starting at the chosen position"),
        ),
    )
    text_start: bpy.props.IntProperty(
        name="From", default=1, min=1, description="First character to keep, starting at 1"
    )
    text_end: bpy.props.IntProperty(
        name="Through", default=1, min=1, description="Last character to keep, starting at 1"
    )
    keep_uppercase_letters: bpy.props.BoolProperty(
        name="Keep Uppercase Letters",
        description="After taking the text portion, keep only its uppercase letters. For a whole IFC class, omit Ifc",
    )
    round_to: bpy.props.FloatProperty(
        name="Round to",
        default=0.0,
        min=0.0,
        precision=4,
        description="Round a numeric query value to the nearest multiple, for example 0.5; use 0 to keep its precision",
    )


class NumberingVariableRow(bpy.types.PropertyGroup, NumberingValueFormat):
    syntax: bpy.props.StringProperty(
        name="Syntax",
        description="count, count(query), query.count, a selector query such as space.Name, "
        "a selector format expression such as upper({{space.Name}}), or empty for just the prefix and suffix",
        options={"TEXTEDIT_UPDATE"},
    )
    style: bpy.props.EnumProperty(name="Format", description="How a counter is written", items=STYLE_ITEMS)
    start: bpy.props.IntProperty(name="Start", default=1)
    prefix: bpy.props.StringProperty(
        name="Prefix", description="Text before the value when it is not empty", options={"TEXTEDIT_UPDATE"}
    )
    suffix: bpy.props.StringProperty(
        name="Suffix", description="Text after the value when it is not empty", options={"TEXTEDIT_UPDATE"}
    )


class NumberingValueSuggestionRow(bpy.types.PropertyGroup):
    label: bpy.props.StringProperty()
    syntax: bpy.props.StringProperty()
    description: bpy.props.StringProperty()


class NumberingReviewRow(bpy.types.PropertyGroup):
    destination: bpy.props.StringProperty()
    previous: bpy.props.StringProperty()
    resulting: bpy.props.StringProperty()
    clear: bpy.props.BoolProperty()


class BIMNumberingProperties(bpy.types.PropertyGroup):
    parent_type: bpy.props.StringProperty(name="Custom Parent Class", default="IfcElement", update=refresh_dialog)
    parent_choice: bpy.props.EnumProperty(name="Parent Class", items=PARENT_CHOICES, get=_get_parent, set=_set_parent)
    selected_types: bpy.props.StringProperty(name="IFC Classes", default="All", update=refresh_dialog)
    class_filter: bpy.props.StringProperty(name="Find IFC Classes", options={"SKIP_SAVE", "TEXTEDIT_UPDATE"})
    class_rows: bpy.props.CollectionProperty(type=NumberingClassRow, options={"SKIP_SAVE"})
    # The UI list needs an index even though class toggles have no active row.
    class_index: bpy.props.IntProperty(min=-1, get=lambda self: -1, set=lambda self, value: None, options={"SKIP_SAVE"})
    review_rows: bpy.props.CollectionProperty(type=NumberingReviewRow, options={"SKIP_SAVE"})
    review_index: bpy.props.IntProperty(min=0, options={"SKIP_SAVE"})
    review_summary: bpy.props.StringProperty(options={"SKIP_SAVE"})
    review_warnings: bpy.props.StringProperty(options={"SKIP_SAVE"})
    preview_error: bpy.props.StringProperty(options={"SKIP_SAVE"})
    selected_toggle: bpy.props.BoolProperty(name="Selected Only", update=refresh_dialog)
    visible_toggle: bpy.props.BoolProperty(name="Visible Only", update=refresh_dialog)
    structural_only: bpy.props.BoolProperty(
        name="Structural Only",
        description="Include IFC elements marked LoadBearing and foundation elements without a LoadBearing value",
        update=refresh_dialog,
    )
    axis_order: bpy.props.EnumProperty(name="Axis Order", items=AXES, default="ZYX")
    x_direction: bpy.props.EnumProperty(name="X Direction", items=DIRECTIONS)
    y_direction: bpy.props.EnumProperty(name="Y Direction", items=DIRECTIONS)
    z_direction: bpy.props.EnumProperty(name="Z Direction", items=DIRECTIONS)
    precision: bpy.props.FloatVectorProperty(
        name="Tolerance (mm)",
        description="Maximum distance from the first object in a group along this axis. "
        "The next axis sorts objects within that group",
        size=3,
        default=(1, 1, 1),
        min=0,
        precision=3,
    )
    location_type: bpy.props.EnumProperty(
        name="Reference Location", items=(("BOUNDING_BOX", "Bounding Box", ""), ("CENTER", "Center", ""))
    )
    variables: bpy.props.CollectionProperty(type=NumberingVariableRow)
    # Keep these RNA names so scenes saved with the prototype can be read as Number Parts.
    format_mode: bpy.props.EnumProperty(
        items=(("PARTS", "Number Parts", "", 1), ("TEMPLATE", "Template", "", 3)),
        default="PARTS",
        options={"HIDDEN"},
    )
    template: bpy.props.StringProperty(default="{N}{E}", options={"HIDDEN"})
    template_variables: bpy.props.CollectionProperty(type=NumberingVariableRow, options={"HIDDEN"})
    # False until the default rows are written, so deleting every row is kept.
    variables_seeded: bpy.props.BoolProperty(options={"HIDDEN"})
    show_storeys: bpy.props.BoolProperty(name="Storey Indices", options={"SKIP_SAVE"})
    save_type: bpy.props.EnumProperty(
        name="Store In",
        items=(("Attribute", "Attribute", ""), ("Pset", "Property Set", "")),
        update=refresh_dialog,
    )
    attribute_name: bpy.props.StringProperty(name="Custom Attribute", default="Tag", update=refresh_dialog)
    attribute_choice: bpy.props.EnumProperty(
        name="IFC Attribute",
        description="Text attributes that every selected object can store a number in",
        items=_attribute_items,
        get=_get_attribute,
        set=_set_attribute,
    )
    pset_name: bpy.props.StringProperty(
        name="Property Set",
        default="Custom Pset",
        update=refresh_dialog,
    )
    pset_choice: bpy.props.StringProperty(
        name="Property Set",
        description="A property set in scope, Common Pset per class, Custom Pset or a schema property set",
        get=_get_pset_choice,
        set=_set_pset_choice,
        search=_pset_search,
        search_options={"SUGGESTION"},
    )
    custom_pset_name: bpy.props.StringProperty(
        name="Custom Property Set", default="Pset_Numbering", update=refresh_dialog
    )
    property_name: bpy.props.StringProperty(
        name="Property",
        default="Number",
        description="A property of the chosen set on the selected objects, or a new property name",
        search=_property_search,
        search_options={"SUGGESTION"},
        update=refresh_dialog,
    )
    remove_toggle: bpy.props.BoolProperty(name="Clear Outside Scope", default=False, update=refresh_dialog)
    check_duplicates_toggle: bpy.props.BoolProperty(
        name="Warn About Duplicate Numbers", default=True, update=refresh_dialog
    )
    preset_name: bpy.props.StringProperty(name="Preset")
    dialog_selection: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    dialog_model: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    dialog_result: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    dialog_action: bpy.props.EnumProperty(
        items=(("ASSIGN", "Assign", ""), ("CLEAR", "Clear", "")), options={"SKIP_SAVE"}, update=refresh_dialog
    )
    dialog_page: bpy.props.EnumProperty(
        items=(
            ("ELEMENTS", "1. Elements", ""),
            ("NUMBERING", "2. Numbering", ""),
            ("REVIEW", "3. Storage and Review", ""),
        ),
        options={"SKIP_SAVE"},
        update=refresh_dialog,
    )


SETTINGS_FIELDS = tuple(key for key in json.loads(encode_settings(NumberingSettings())) if key != "variables")


def read_variables(props) -> list[dict]:
    if not props.variables_seeded:
        return [{key: getattr(variable, key) for key, _ in VARIABLE_FIELDS} for variable in DEFAULT_VARIABLES]
    return [{key: getattr(row, key) for key, _ in VARIABLE_FIELDS} for row in props.variables]


def write_variables(props, variables: list[dict]) -> None:
    props.variables.clear()
    for variable in variables:
        row = props.variables.add()
        for key, value in variable.items():
            setattr(row, key, value)
    props.variables_seeded = True


def selected_class_names(props) -> tuple[str, ...]:
    return tuple(part.strip() for part in props.selected_types.split(",") if part.strip())


def read_settings(props) -> NumberingSettings:
    data = {key: getattr(props, key) for key in SETTINGS_FIELDS}
    data["precision"] = list(data["precision"])
    data["selected_types"] = selected_class_names(props)
    data["variables"] = read_variables(props)
    return decode_settings(json.dumps(data), migrate_legacy_slices=False).settings


def apply_settings(props, settings: NumberingSettings) -> None:
    data = json.loads(encode_settings(settings))
    data["selected_types"] = ", ".join(settings.selected_types)
    dialog_model = props.dialog_model
    props.dialog_model = ""
    try:
        for key in SETTINGS_FIELDS:
            setattr(props, key, data[key])
        write_variables(props, data["variables"])
        props.format_mode = "PARTS"
        props.class_filter = ""
        props.remove_toggle = False
    finally:
        props.dialog_model = dialog_model


def begin_dialog(context):
    saved = context.scene.BIMNumberingProperties
    draft = context.window_manager.BIMNumberingDraft
    end_dialog(context)
    if not saved.variables_seeded:
        write_variables(saved, read_variables(saved))
    for key in (*SETTINGS_FIELDS, "preset_name"):
        setattr(draft, key, getattr(saved, key))
    if saved.format_mode == "TEMPLATE":
        variables = {
            row.name: {key: getattr(row, key) for key, _ in TEMPLATE_VARIABLE_FIELDS}
            for row in saved.template_variables
        }
        legacy = {"format_mode": "TEMPLATE", "template": saved.template, "template_variables": variables}
        write_variables(draft, json.loads(encode_settings(decode_settings(json.dumps(legacy)).settings))["variables"])
    else:
        variables = read_variables(saved)
        for variable in variables:
            variable["syntax"] = migrate_class_slice(variable["syntax"])
        write_variables(draft, variables)
    draft.selected_toggle = True
    draft.remove_toggle = False
    draft.dialog_selection = json.dumps(
        [
            obj.name_full
            for obj in context.selected_objects
            if not tool.Project.Link.is_linked_element(obj) and tool.Ifc.get_entity(obj) is not None
        ]
    )
    draft.dialog_result = ""
    draft.dialog_page = "ELEMENTS"
    draft.dialog_action = "ASSIGN"
    draft.class_filter = ""
    draft.review_index = 0
    draft.dialog_model = str(id(tool.Ifc.get()))
    refresh_dialog(draft, context)
    return draft


def end_dialog(context):
    from . import ui

    draft = context.window_manager.BIMNumberingDraft
    _review_attribute_items.pop(draft.as_pointer(), None)
    _storage_suggestions.clear()
    ui.clear_value_suggestions()
    draft.dialog_model = ""
    draft.dialog_selection = ""
    draft.class_rows.clear()
    draft.review_rows.clear()


def get_properties(context):
    draft = context.window_manager.BIMNumberingDraft
    return draft if draft.dialog_model == str(id(tool.Ifc.get())) else context.scene.BIMNumberingProperties


def opening_selection(draft) -> frozenset[str]:
    return frozenset(json.loads(draft.dialog_selection))
