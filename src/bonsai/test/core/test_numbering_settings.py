# This file was generated with the assistance of an AI coding tool.
import json

import pytest

from bonsai.core import numbering_settings


def test_imports_flat_legacy_preset_without_enabling_cleanup():
    raw = {
        "selected_types": ["IfcDoor"],
        "axis_order": "ZYX",
        "precision": [1, 2, 3],
        "format": "{S}-[T]{T}",
        "remove_toggle": True,
        "pset_name": "Custom Pset",
        "obsolete": 1,
    }
    result = numbering_settings.decode_settings(json.dumps(raw))
    assert result.settings.selected_types == ("IfcDoor",)
    assert result.settings.options.tolerances_mm == (1, 2, 3)
    assert result.settings.options.format == "{S}-[T]{T}"
    assert result.settings.pset_name == "Custom Pset"
    assert result.unknown_keys == ("obsolete",)
    assert json.loads(numbering_settings.encode_settings(result.settings))["remove_toggle"] is False
    assert (
        numbering_settings.decode_settings(numbering_settings.encode_settings(result.settings)).settings
        == result.settings
    )


@pytest.mark.parametrize("raw", ["{", "[]", '{"precision":[1,-2,3]}', '{"selected_types":"IfcDoor"}'])
def test_invalid_preset_is_rejected_as_a_whole(raw):
    with pytest.raises(ValueError):
        numbering_settings.decode_settings(raw)


def test_empty_class_filter_stays_empty():
    assert numbering_settings.decode_settings('{"selected_types":[]}').settings.selected_types == ()
    assert numbering_settings.decode_settings("{}").settings.selected_types == ("All",)


@pytest.mark.parametrize(
    "value",
    [
        {"initial_element_number": 2**31},
        {"precision": [1e100, 0, 0]},
        {"format": "A\x00{E}"},
        {"selected_types": ["IfcDoor\x00"]},
    ],
)
def test_rejects_presets_that_cannot_round_trip_through_blender(value):
    with pytest.raises(ValueError):
        numbering_settings.decode_settings(json.dumps(value))
