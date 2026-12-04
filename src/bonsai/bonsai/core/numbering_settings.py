# This file was generated with the assistance of an AI coding tool.
"""Read and write the standalone numbering tool's flat preset format."""

import json
from dataclasses import dataclass

from bonsai.core.numbering import NumberingOptions


@dataclass(frozen=True)
class NumberingSettings:
    options: NumberingOptions = NumberingOptions()
    location_type: str = "BOUNDING_BOX"
    parent_type: str = "IfcElement"
    selected_types: tuple[str, ...] = ("All",)
    selected_toggle: bool = False
    visible_toggle: bool = False
    save_type: str = "Attribute"
    attribute_name: str = "Tag"
    pset_name: str = "Custom Pset"
    custom_pset_name: str = "Pset_Numbering"
    property_name: str = "Number"
    check_duplicates_toggle: bool = True
    structural_only: bool = False


@dataclass(frozen=True)
class PresetResult:
    settings: NumberingSettings
    unknown_keys: tuple[str, ...]


def decode_settings(payload: str) -> PresetResult:
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("A numbering preset must contain a JSON object.")
    known = set(json.loads(encode_settings(NumberingSettings())))

    def field(name, default):
        value = data.get(name, default)
        if type(value) is not type(default):
            raise ValueError(f"Invalid value for {name}.")
        if isinstance(value, str) and ("\x00" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value)):
            raise ValueError(f"Invalid text in {name}.")
        if type(value) is int and not -(2**31) <= value < 2**31:
            raise ValueError(f"{name} is outside the Blender integer range.")
        return value

    def direction(axis):
        value = data.get(f"{axis}_direction", 1)
        if str(value) not in ("1", "-1"):
            raise ValueError(f"Invalid direction for {axis}.")
        return int(value)

    tolerances = field("precision", [1, 1, 1])
    classes = field("selected_types", ["All"])
    if any(type(n) not in (int, float) or not 0 <= n <= 3.402823466e38 for n in tolerances) or any(
        not isinstance(name, str)
        or not name.strip()
        or "\x00" in name
        or any(0xD800 <= ord(char) <= 0xDFFF for char in name)
        for name in classes
    ):
        raise ValueError("Invalid precision or selected types.")
    options = NumberingOptions(
        axis_order=field("axis_order", "ZYX"),
        directions=tuple(direction(axis) for axis in "xyz"),
        tolerances_mm=tuple(tolerances),
        initial_element_number=field("initial_element_number", 1),
        initial_type_number=field("initial_type_number", 1),
        initial_storey_number=field("initial_storey_number", 0),
        element_system=field("element_numbering", "number"),
        type_system=field("type_numbering", "number"),
        storey_system=field("storey_numbering", "number"),
        format=field("format", NumberingOptions().format),
    )
    location, save_type = field("location_type", "BOUNDING_BOX"), field("save_type", "Attribute")
    if location not in ("CENTER", "BOUNDING_BOX") or save_type not in ("Attribute", "Pset"):
        raise ValueError("Invalid reference location or storage mode.")
    parent, attribute = field("parent_type", "IfcElement"), field("attribute_name", "Tag")
    settings = NumberingSettings(
        options,
        location,
        field("parent_type_other", "IfcElement") if parent == "Other" else parent,
        tuple(dict.fromkeys(classes)),
        field("selected_toggle", False),
        field("visible_toggle", False),
        save_type,
        field("attribute_name_other", "Tag") if attribute == "Other" else attribute,
        field("pset_name", "Custom Pset"),
        field("custom_pset_name", "Pset_Numbering"),
        field("property_name", "Number"),
        field("check_duplicates_toggle", True),
        field("structural_only", False),
    )
    return PresetResult(settings, tuple(sorted(data.keys() - known)))


def encode_settings(settings: NumberingSettings) -> str:
    options = settings.options
    return json.dumps(
        {
            "axis_order": options.axis_order,
            **{f"{axis}_direction": str(value) for axis, value in zip("xyz", options.directions)},
            "precision": list(options.tolerances_mm),
            "initial_element_number": options.initial_element_number,
            "initial_type_number": options.initial_type_number,
            "initial_storey_number": options.initial_storey_number,
            "element_numbering": options.element_system,
            "type_numbering": options.type_system,
            "storey_numbering": options.storey_system,
            "format": options.format,
            "location_type": settings.location_type,
            "parent_type": settings.parent_type
            if settings.parent_type in ("IfcElement", "IfcProduct", "IfcGridAxis")
            else "Other",
            "parent_type_other": settings.parent_type,
            "selected_types": list(settings.selected_types),
            "selected_toggle": settings.selected_toggle,
            "visible_toggle": settings.visible_toggle,
            "save_type": settings.save_type,
            "attribute_name": settings.attribute_name
            if settings.attribute_name in ("Tag", "Name", "Description", "AxisTag")
            else "Other",
            "attribute_name_other": settings.attribute_name,
            "pset_name": settings.pset_name,
            "custom_pset_name": settings.custom_pset_name,
            "property_name": settings.property_name,
            "check_duplicates_toggle": settings.check_duplicates_toggle,
            "structural_only": settings.structural_only,
            "remove_toggle": False,
        },
        ensure_ascii=False,
    )
