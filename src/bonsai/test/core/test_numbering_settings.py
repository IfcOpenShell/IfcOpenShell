# This file was generated with the assistance of an AI coding tool.
import json

import pytest

from bonsai.core import numbering_settings


def test_preset_round_trips_and_reports_unknown_keys():
    raw = {
        "selected_types": ["IfcDoor"],
        "axis_order": "ZYX",
        "precision": [1, 2, 3],
        "parent_type": "IfcBuiltElement",
        "attribute_name": "ObjectType",
        "remove_toggle": True,
        "pset_name": "Custom Pset",
        "obsolete": 1,
    }
    result = numbering_settings.decode_settings(json.dumps(raw))
    assert result.settings.selected_types == ("IfcDoor",)
    assert result.settings.options.tolerances_mm == (1, 2, 3)
    assert result.settings.parent_type == "IfcBuiltElement"
    assert result.settings.attribute_name == "ObjectType"
    assert result.settings.options.variables == numbering_settings.NumberingOptions().variables
    assert result.unknown_keys == ("obsolete", "remove_toggle")
    assert "remove_toggle" not in json.loads(numbering_settings.encode_settings(result.settings))
    assert (
        numbering_settings.decode_settings(numbering_settings.encode_settings(result.settings)).settings
        == result.settings
    )


@pytest.mark.parametrize("raw", ["{", "[]", '{"precision":[1,-2,3]}', '{"selected_types":"IfcDoor"}'])
def test_invalid_preset_is_rejected_as_a_whole(raw):
    with pytest.raises(ValueError):
        numbering_settings.decode_settings(raw)


def test_variables_round_trip():
    raw = {
        "variables": [
            {"syntax": "count", "style": "number_ext", "start": 5},
            {"syntax": "upper({{space.Name}})", "prefix": "Space:", "suffix": ""},
        ],
    }
    settings = numbering_settings.decode_settings(json.dumps(raw)).settings
    assert settings.options.variables[1].prefix == "Space:"
    assert settings.options.variables[0].start == 5
    assert numbering_settings.decode_settings(numbering_settings.encode_settings(settings)).settings == settings


def test_empty_class_filter_stays_empty():
    assert numbering_settings.decode_settings('{"selected_types":[]}').settings.selected_types == ()
    assert numbering_settings.decode_settings("{}").settings.selected_types == ("All",)


@pytest.mark.parametrize(
    "value",
    [
        {"precision": [1e100, 0, 0]},
        {"variables": [{"syntax": "count", "prefix": "A\x00"}]},
        {"selected_types": ["IfcDoor\x00"]},
        {"variables": [{"syntax": "count", "start": 2**31}]},
        {"variables": [{"syntax": "co\x00unt"}]},
        {"variables": ["E"]},
    ],
)
def test_rejects_presets_that_cannot_round_trip_through_blender(value):
    with pytest.raises(ValueError):
        numbering_settings.decode_settings(json.dumps(value))
