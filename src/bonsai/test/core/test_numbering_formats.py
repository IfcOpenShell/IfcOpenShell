# This file was generated with the assistance of an AI coding tool.
import json
import struct

import pytest

from bonsai.core.numbering import NumberingItem, NumberingOptions, NumberingVariable, plan_numbers
from bonsai.core.numbering_settings import decode_settings, encode_settings


def number_part(value, *, syntax="Name", **settings):
    item = NumberingItem(1, None, "IfcDoor", (0, 0, 0), (0, 0, 0), ((syntax, value),))
    options = NumberingOptions(variables=(NumberingVariable(syntax, **settings),))
    return plan_numbers((item,), options).assignments[0][1]


def test_text_range_is_one_based_inclusive_and_affixes_are_applied_last():
    assert (
        number_part(
            "IfcDoor", text_slice="range", text_start=4, text_end=5, text_format="upper", prefix="<", suffix=">"
        )
        == "<DO>"
    )
    assert number_part("IfcDoor", text_slice="to_end", text_start=4, text_format="lower") == "door"


@pytest.mark.parametrize(("ifc_class", "abbreviation"), [("IfcCurtainWall", "CW"), ("IfcWallStandardCase", "WSC")])
def test_uppercase_letters_can_abbreviate_an_ifc_class(ifc_class, abbreviation):
    assert number_part(ifc_class, syntax="class", keep_uppercase_letters=True) == abbreviation
    assert (
        number_part(ifc_class, syntax="class", text_slice="to_end", text_start=4, keep_uppercase_letters=True)
        == abbreviation
    )


def test_uppercase_letter_selection_runs_after_slicing_and_before_casing():
    assert (
        number_part(
            "Skip Café Étage 2 AB",
            text_slice="to_end",
            text_start=6,
            keep_uppercase_letters=True,
            text_format="lower",
            prefix="[",
            suffix="]",
        )
        == "[céab]"
    )
    assert number_part("IfcCurtainWall", keep_uppercase_letters=True) == "ICW"
    assert number_part(12.26, keep_uppercase_letters=True) == "12.26"


def test_rounding_uses_an_increment_and_keeps_non_numeric_query_values():
    assert number_part(12.26, round_to=0.5, suffix=" mm") == "12.5 mm"
    assert number_part("12.26", round_to=0.5) == "12.26"
    assert number_part("12.5 m", round_to=0.5) == "12.5 m"
    assert number_part(0.0, round_to=0.5, prefix="[") == "[0.0"
    assert number_part(12, round_to=5, text_slice="to_end", text_start=2) == "12"
    assert number_part(12.26, text_slice="to_end", text_start=2) == "12.26"


# 0.10000000149011612 is 0.1 as Blender's single-precision FloatProperty stores it.
@pytest.mark.parametrize(
    ("value", "round_to", "expected"),
    [
        (114.57, 0.10000000149011612, "114.6"),
        (12.0, 0.10000000149011612, "12.0"),
        (0.25, 0.10000000149011612, "0.3"),
        (2.45, 0.10000000149011612, "2.5"),
        (-0.04, 0.10000000149011612, "0.0"),
        (-0.25, 0.10000000149011612, "-0.3"),
        (12.5, 1.0, "13"),
        (114.57, 10.0, "110"),
        (114.567, 0.009999999776482582, "114.57"),
    ],
)
def test_rounding_reads_single_precision_increments_and_rounds_halves_up(value, round_to, expected):
    assert number_part(value, round_to=round_to) == expected


def test_rounding_keeps_increments_with_more_than_six_significant_digits():
    step = 123.4567
    blender_step = struct.unpack("=f", struct.pack("=f", step))[0]
    assert number_part(123.4568, round_to=step) == "123.4567"
    assert number_part(123.4568, round_to=blender_step) == "123.4567"


def test_reversed_character_range_is_reported():
    with pytest.raises(ValueError, match="Through"):
        number_part("IfcDoor", text_slice="range", text_start=4, text_end=3)


def test_old_template_preset_becomes_ordered_parts_with_literal_separators():
    payload = {
        "format_mode": "TEMPLATE",
        "template": "{Code}-{E}/{E}",
        "template_variables": {
            "Code": {"syntax": "class[3:]", "text_format": "upper"},
            "E": {"syntax": "count", "start": 4},
        },
    }
    settings = decode_settings(json.dumps(payload)).settings
    rows = settings.options.variables
    assert [row.syntax for row in rows] == ["substr({{class}}, 3)", "", "count", "", "count"]
    assert (rows[1].prefix, rows[3].prefix, rows[2].start, rows[0].text_format) == ("-", "/", 4, "upper")
    assert "format_mode" not in json.loads(encode_settings(settings))
    assert decode_settings(encode_settings(settings)).settings == settings


def test_parts_preset_remembers_the_new_format_settings():
    payload = {
        "variables": [
            {
                "syntax": "Name",
                "text_slice": "to_end",
                "text_start": 4,
                "round_to": 1,
                "text_format": "upper",
                "keep_uppercase_letters": True,
                "prefix": "<",
                "suffix": ">",
            }
        ]
    }
    settings = decode_settings(json.dumps(payload)).settings
    assert settings.options.variables[0].round_to == 1
    assert settings.options.variables[0].keep_uppercase_letters
    assert decode_settings(encode_settings(settings)).settings == settings
