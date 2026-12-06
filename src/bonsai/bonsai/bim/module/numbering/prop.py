# This file was generated with the assistance of an AI coding tool.
import json

import bpy
import ifcopenshell.util.element
import ifcopenshell.util.pset

import bonsai.tool as tool
from bonsai.core.numbering import DEFAULT_VARIABLES
from bonsai.core.numbering_settings import (
    VARIABLE_FIELDS,
    NumberingSettings,
    decode_settings,
    encode_settings,
)
from bonsai.tool import numbering_storage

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
# Blender needs the enum item strings kept alive between calls, so the last list is cached here.
_attribute_items_cache: dict = {"key": None, "items": []}


def _class_names(parent_type):
    model = tool.Ifc.get()
    if not model:
        return []
    try:
        return sorted({entity.is_a() for entity in model.by_type(parent_type)})
    except RuntimeError:
        return []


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


def _update_class_filter(self, context):
    self.class_index = 0


def refresh_dialog(state, context):
    if context is not None and state.dialog_model and state.dialog_model == str(id(tool.Ifc.get())):
        from . import ui

        ui.refresh_dialog_lists(state, context)


def _selection_entities(props, context) -> list:
    """IFC entities of the dialog's opening selection, or of the current selection outside the dialog."""
    if props.dialog_model:
        names = opening_selection(props)
    else:
        names = {obj.name_full for obj in getattr(context, "selected_objects", ())}
    objects = (bpy.data.objects.get(name) for name in sorted(names))
    return [entity for obj in objects if obj and (entity := tool.Ifc.get_entity(obj))]


def _attribute_items(self, context):
    model = tool.Ifc.get()
    classes = tuple(sorted({entity.is_a() for entity in _selection_entities(self, context)})) if model else ()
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


def _selected_psets(props, context) -> dict[str, dict]:
    """Property set name -> {property: example value} across the selected objects, type sets included."""
    result: dict[str, dict] = {}
    for entity in _selection_entities(props, context):
        for name, properties in ifcopenshell.util.element.get_psets(entity, psets_only=True).items():
            values = result.setdefault(name, {})
            for prop_name, value in properties.items():
                if prop_name != "id":
                    values.setdefault(prop_name, value)
    return result


def _matches(text, value):
    return text.casefold() in value.casefold()


def _pset_search(self, context, text):
    model = tool.Ifc.get()
    existing = _selected_psets(self, context)
    results = [(name, "On the selected objects") for name in sorted(existing) if _matches(text, name)]
    classes = [part.strip() for part in self.selected_types.split(",")]
    classes = _class_names(self.parent_type) if "All" in classes else classes
    names = {"Common", "Custom Pset"}
    if model and classes:
        templates = ifcopenshell.util.pset.get_template(model.schema_identifier)
        try:
            names.update(
                set.intersection(*(set(templates.get_applicable_names(name, pset_only=True)) for name in classes))
            )
        except (RuntimeError, ValueError):
            pass
    descriptions = {"Common": "The common set for each class", "Custom Pset": "A property set you name"}
    results += [
        (name, descriptions.get(name, "Schema template"))
        for name in sorted(names - existing.keys())
        if _matches(text, name)
    ]
    return results


def _property_search(self, context, text):
    pset_name = self.custom_pset_name if self.pset_name in ("Custom Pset", "Custom") else self.pset_name
    existing = _selected_psets(self, context).get(pset_name, {})
    results = [(name, f"e.g. {value}") for name, value in sorted(existing.items()) if _matches(text, name)]
    model = tool.Ifc.get()
    template = ifcopenshell.util.pset.get_template(model.schema_identifier).get_by_name(pset_name) if model else None
    if template:
        names = {prop.Name for prop in template.HasPropertyTemplates} - existing.keys()
        results += [(name, "Schema template") for name in sorted(names) if _matches(text, name)]
    return results


class NumberingClassRow(bpy.types.PropertyGroup):
    count: bpy.props.IntProperty()


class NumberingVariableRow(bpy.types.PropertyGroup):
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


class NumberingReviewRow(bpy.types.PropertyGroup):
    destination: bpy.props.StringProperty()
    previous: bpy.props.StringProperty()
    resulting: bpy.props.StringProperty()
    clear: bpy.props.BoolProperty()


class BIMNumberingProperties(bpy.types.PropertyGroup):
    parent_type: bpy.props.StringProperty(name="Custom Parent Class", default="IfcElement", update=refresh_dialog)
    parent_choice: bpy.props.EnumProperty(name="Parent Class", items=PARENT_CHOICES, get=_get_parent, set=_set_parent)
    selected_types: bpy.props.StringProperty(name="IFC Classes", default="All", update=refresh_dialog)
    class_filter: bpy.props.StringProperty(
        name="Find IFC Classes", options={"SKIP_SAVE", "TEXTEDIT_UPDATE"}, update=_update_class_filter
    )
    class_rows: bpy.props.CollectionProperty(type=NumberingClassRow, options={"SKIP_SAVE"})
    class_index: bpy.props.IntProperty(min=0, options={"SKIP_SAVE"})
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
        description="A property set of the selected objects, Common, Custom Pset or a schema property set",
        search=_pset_search,
        search_options={"SUGGESTION"},
        update=refresh_dialog,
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
    return decode_settings(json.dumps(data)).settings


def apply_settings(props, settings: NumberingSettings) -> None:
    data = json.loads(encode_settings(settings))
    data["selected_types"] = ", ".join(settings.selected_types)
    dialog_model = props.dialog_model
    props.dialog_model = ""
    try:
        for key in SETTINGS_FIELDS:
            setattr(props, key, data[key])
        write_variables(props, data["variables"])
        props.class_filter = ""
        props.remove_toggle = False
    finally:
        props.dialog_model = dialog_model


def begin_dialog(context):
    saved = context.scene.BIMNumberingProperties
    draft = context.window_manager.BIMNumberingDraft
    draft.dialog_model = ""
    if not saved.variables_seeded:
        write_variables(saved, read_variables(saved))
    for key in (*SETTINGS_FIELDS, "preset_name"):
        setattr(draft, key, getattr(saved, key))
    write_variables(draft, read_variables(saved))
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
    draft = context.window_manager.BIMNumberingDraft
    draft.dialog_model = ""
    draft.dialog_selection = ""
    draft.class_rows.clear()
    draft.review_rows.clear()


def get_properties(context):
    draft = context.window_manager.BIMNumberingDraft
    return draft if draft.dialog_model == str(id(tool.Ifc.get())) else context.scene.BIMNumberingProperties


def opening_selection(draft) -> frozenset[str]:
    return frozenset(json.loads(draft.dialog_selection))
