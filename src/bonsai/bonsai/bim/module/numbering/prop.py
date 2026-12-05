# This file was generated with the assistance of an AI coding tool.
import json

import bpy
import ifcopenshell.util.pset

import bonsai.tool as tool
from bonsai.core.numbering_settings import NumberingSettings, decode_settings, encode_settings

FORMAT = "E{E}S{S}[T]{T}"
SYSTEM_ITEMS = (
    ("number", "Decimal (1, 2, 3)", "Use decimal numbers"),
    ("number_ext", "Zero Padded (01, 02, 03)", "Pad the number with leading zeroes to match the range"),
    ("lower_letter", "Lowercase (a, b, c)", "Continue with aa, ab and so on after z"),
    ("upper_letter", "Uppercase (A, B, C)", "Continue with AA, AB and so on after Z"),
)
DIRECTIONS = (("1", "Ascending", ""), ("-1", "Descending", ""))
AXES = tuple((axes, "/".join(axes), "") for axes in ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"))
PARENT_CHOICES = (
    ("IfcElement", "IfcElement", "Building elements such as doors and walls"),
    ("IfcProduct", "IfcProduct", "Products including building elements and spatial objects"),
    ("IfcGridAxis", "IfcGridAxis", "Grid axes"),
    ("Other", "Other IFC Class", "Enter a parent IFC class"),
)
ATTRIBUTE_CHOICES = (
    ("Tag", "Tag", ""),
    ("Name", "Name", ""),
    ("Description", "Description", ""),
    ("AxisTag", "AxisTag", ""),
    ("Other", "Other IFC Attribute", "Enter an IFC attribute name"),
)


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


def _get_attribute(self):
    return _choice_index(ATTRIBUTE_CHOICES, self.attribute_name)


def _set_attribute(self, index):
    self.attribute_name = ATTRIBUTE_CHOICES[index][0] if index < len(ATTRIBUTE_CHOICES) - 1 else ""


def _pset_search(self, context, text):
    model = tool.Ifc.get()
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
    return [name for name in sorted(names) if text.casefold() in name.casefold()]


class NumberingClassRow(bpy.types.PropertyGroup):
    count: bpy.props.IntProperty()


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
    initial_element_number: bpy.props.IntProperty(name="Element Start", default=1)
    initial_type_number: bpy.props.IntProperty(name="Class Start", default=1)
    initial_storey_number: bpy.props.IntProperty(name="Storey Start", default=0)
    element_numbering: bpy.props.EnumProperty(name="Element Numbering", items=SYSTEM_ITEMS)
    type_numbering: bpy.props.EnumProperty(name="Class Numbering", items=SYSTEM_ITEMS)
    storey_numbering: bpy.props.EnumProperty(
        name="Storey Numbering", items=(*SYSTEM_ITEMS, ("custom", "Custom", "Use stored storey indices"))
    )
    format: bpy.props.StringProperty(
        name="Format",
        default=FORMAT,
        description="Use {E} for the overall counter, {T} per IFC class, {S} for the storey, and "
        "[T], [TT] or [TF] for the IFC class name",
    )
    save_type: bpy.props.EnumProperty(
        name="Store In",
        items=(("Attribute", "Attribute", ""), ("Pset", "Property Set", "")),
        update=refresh_dialog,
    )
    attribute_name: bpy.props.StringProperty(name="Custom Attribute", default="Tag", update=refresh_dialog)
    attribute_choice: bpy.props.EnumProperty(
        name="IFC Attribute", items=ATTRIBUTE_CHOICES, get=_get_attribute, set=_set_attribute
    )
    pset_name: bpy.props.StringProperty(
        name="Property Set",
        default="Custom Pset",
        description="Common, Custom Pset or a schema property set",
        search=_pset_search,
        update=refresh_dialog,
    )
    custom_pset_name: bpy.props.StringProperty(
        name="Custom Property Set", default="Pset_Numbering", update=refresh_dialog
    )
    property_name: bpy.props.StringProperty(name="Property", default="Number", update=refresh_dialog)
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


SETTINGS_FIELDS = tuple(
    key
    for key in json.loads(encode_settings(NumberingSettings()))
    if key not in {"parent_type_other", "attribute_name_other", "remove_toggle"}
)


def selected_class_names(props) -> tuple[str, ...]:
    return tuple(part.strip() for part in props.selected_types.split(",") if part.strip())


def read_settings(props) -> NumberingSettings:
    data = {key: getattr(props, key) for key in SETTINGS_FIELDS}
    data["precision"] = list(data["precision"])
    data["selected_types"] = selected_class_names(props)
    return decode_settings(json.dumps(data)).settings


def apply_settings(props, settings: NumberingSettings) -> None:
    data = json.loads(encode_settings(settings))
    data["selected_types"] = ", ".join(settings.selected_types)
    data["parent_type"], data["attribute_name"] = settings.parent_type, settings.attribute_name
    dialog_model = props.dialog_model
    props.dialog_model = ""
    try:
        for key in SETTINGS_FIELDS:
            setattr(props, key, data[key])
        props.class_filter = ""
        props.remove_toggle = False
    finally:
        props.dialog_model = dialog_model


def begin_dialog(context):
    saved = context.scene.BIMNumberingProperties
    draft = context.window_manager.BIMNumberingDraft
    draft.dialog_model = ""
    for key in (*SETTINGS_FIELDS, "preset_name"):
        setattr(draft, key, getattr(saved, key))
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
