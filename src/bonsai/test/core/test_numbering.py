# This file was generated with the assistance of an AI coding tool.
from dataclasses import replace

import pytest

from bonsai.core import numbering


def item(step_id, x, y, ifc_class="IfcDoor", storey=None):
    return numbering.NumberingItem(step_id, None, ifc_class, (x, y, 0), (0, 0, 0), storey)


@pytest.mark.parametrize("direction, expected", [(1, [2, 1, 3]), (-1, [3, 2, 1])])
def test_groups_nearby_positions_without_chaining(direction, expected):
    options = numbering.NumberingOptions(axis_order="XYZ", directions=(direction, 1, 1), format="{E}")
    result = numbering.plan_numbers([item(3, 1.6, 2), item(1, 0, 3), item(2, 0.8, 1)], options)
    assert [step_id for step_id, _ in result.assignments] == expected


def test_group_boundary_and_ties_are_stable():
    options = numbering.NumberingOptions(axis_order="XYZ")
    result = numbering.plan_numbers([item(3, 0, 4), item(2, 1, 1), item(1, 0, 4)], options)
    assert [step_id for step_id, _ in result.assignments] == [2, 1, 3]


def test_formats_are_legacy_compatible():
    options = numbering.NumberingOptions(format="E{E}-T{T}-S{S}-[T]-[TT]-[TF]", initial_storey_number=10)
    result = numbering.plan_numbers([item(1, 0, 0, "IfcFireDoor", 7), item(2, 0, 0, "IfcWall")], options)
    assert result.assignments == ((1, "E1-T1-S17-F-FD-FireDoor"), (2, "E2-T1-Sx-W-W-Wall"))
    assert result.missing_storeys == (2,)


def test_padding_accounts_for_generated_values():
    options = numbering.NumberingOptions(format="{E}", initial_element_number=98, element_system="number_ext")
    items = [item(i, 0, 0) for i in range(1, 4)]
    assert numbering.plan_numbers(items, options).assignments == ((1, "098"), (2, "099"), (3, "100"))
    alphabetic = replace(options, initial_element_number=25, element_system="upper_letter")
    assert numbering.plan_numbers(items, alphabetic).assignments == ((1, "Y"), (2, "Z"), (3, "AA"))
    assert numbering.plan_numbers(items, replace(alphabetic, initial_element_number=-1)).assignments == (
        (1, "(A)"),
        (2, "0"),
        (3, "A"),
    )


def test_rejects_nonfinite_positions():
    with pytest.raises(ValueError, match="finite"):
        numbering.plan_numbers([item(1, float("nan"), 0)], numbering.NumberingOptions())
