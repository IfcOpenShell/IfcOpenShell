# This file was generated with the assistance of an AI coding tool.
import pytest

from bonsai.core import numbering
from bonsai.core.numbering import NumberingVariable as Var


def item(step_id, x, y, ifc_class="IfcDoor", storey=None, **values):
    index = None if storey is None else numbering.OrdinalIndex(storey)
    values = {"class": ifc_class, "storey": index, **values}
    return numbering.NumberingItem(step_id, None, ifc_class, (x, y, 0), (0, 0, 0), tuple(values.items()))


def options(*variables, **kwargs):
    return numbering.NumberingOptions(variables=variables, **{"axis_order": "XYZ", **kwargs})


def numbers(items, opts):
    return [number for _, number in numbering.plan_numbers(items, opts).assignments]


@pytest.mark.parametrize("direction, expected", [(1, [2, 1, 3]), (-1, [3, 2, 1])])
def test_groups_nearby_positions_without_chaining(direction, expected):
    opts = options(Var("count"), directions=(direction, 1, 1))
    result = numbering.plan_numbers([item(3, 1.6, 2), item(1, 0, 3), item(2, 0.8, 1)], opts)
    assert [step_id for step_id, _ in result.assignments] == expected


def test_group_boundary_and_ties_are_stable():
    opts = numbering.NumberingOptions(axis_order="XYZ")
    result = numbering.plan_numbers([item(3, 0, 4), item(2, 1, 1), item(1, 0, 4)], opts)
    assert [step_id for step_id, _ in result.assignments] == [2, 1, 3]


def test_parts_are_joined_in_row_order():
    parts = (Var("count", prefix="E"), Var("upper({{class}})", prefix="-"), Var("storey.count", suffix="S"))
    door = item(1, 0, 0, "IfcDoor", 2, **{"upper({{class}})": "IFCDOOR"})
    assert numbers([door], options(*parts)) == ["E1-IFCDOOR3S"]
    assert numbers([door], options(*reversed(parts))) == ["3S-IFCDOORE1"]


def test_default_variables_use_full_class_names_and_separate_counters():
    classes = (
        "IfcWall",
        "IfcWindow",
        "IfcWallStandardCase",
        "IfcWall",
        "IfcWallStandardCase",
    )
    items = [
        numbering.NumberingItem(i, None, ifc_class, (i, 0, 0), (0, 0, 0))
        for i, ifc_class in enumerate(classes, start=1)
    ]
    assert numbers(items, numbering.NumberingOptions(axis_order="XYZ")) == [
        "Wall-1",
        "Window-1",
        "WallStandardCase-1",
        "Wall-2",
        "WallStandardCase-2",
    ]


def test_padding_accounts_for_generated_values():
    items = [item(i, 0, 0) for i in range(1, 4)]
    assert numbers(items, options(Var("count", "number_ext", 98))) == ["098", "099", "100"]
    assert numbers(items, options(Var("count", "upper_letter", 25))) == ["Y", "Z", "AA"]
    assert numbers(items, options(Var("count", "upper_letter", -1))) == ["(A)", "0", "A"]


def test_ordinal_counts_distinct_values_in_spatial_order():
    opts = options(Var("type.count", suffix="."), Var("count(type)"))
    items = [item(1, 0, 0, type="A"), item(2, 1, 0, type="B"), item(3, 2, 0, type="A"), item(4, 3, 0, type="B")]
    assert numbers(items, opts) == ["1.1", "2.1", "1.2", "2.2"]


def test_integer_values_are_numbered_not_used_as_indices():
    opts = options(Var("type.count"))
    items = [item(1, 0, 0, type=3784232), item(2, 1, 0, type=1389515), item(3, 2, 0, type=3784232)]
    assert numbers(items, opts) == ["1", "2", "1"]


def test_same_query_can_feed_ordinal_and_restarting_counters():
    opts = options(Var("storey.count", start=1, suffix="."), Var("count(storey)"))
    items = [
        numbering.NumberingItem(
            i,
            None,
            "IfcDoor",
            (i, 0, 0),
            (0, 0, 0),
            ((("ordinal", "storey"), numbering.OrdinalIndex(i // 2)), (("restart", "storey"), f"#{i // 2}")),
        )
        for i in range(4)
    ]
    assert numbers(items, opts) == ["1.1", "1.2", "2.1", "2.2"]


def test_values_are_inserted_as_is_and_skip_prefix_and_suffix_when_empty():
    opts = options(Var("count"), Var("space.Name", prefix="Space:", suffix="!"), Var("", prefix="/"))
    items = [item(1, 0, 0, **{"space.Name": "Bedroom"}), item(2, 1, 0)]
    assert numbers(items, opts) == ["1Space:Bedroom!/", "2/"]


def test_mockup_number():
    opts = options(
        Var("count(class)"),
        Var("substr({{class}}, 3, 4)"),
        Var("type.count", suffix="T"),
        Var("storey.count", start=1, suffix="S-"),
        Var("upper({{space.Name}})", prefix="Space:"),
    )
    door = item(1, 0, 0, storey=0, type="T1", **{"substr({{class}}, 3, 4)": "D", "upper({{space.Name}})": "BEDROOM"})
    assert numbers([door], opts) == ["1D1T1S-Space:BEDROOM"]


@pytest.mark.parametrize(
    "syntax, expected",
    [
        ("", ("text", None)),
        ("count", ("count", None)),
        (" count( class ) ", ("restart", "class")),
        ("storey.count", ("ordinal", "storey")),
        ("Pset_Wall.Number", ("value", "Pset_Wall.Number")),
        ("upper({{type.Name}}).count", ("value", "upper({{type.Name}}).count")),
    ],
)
def test_parse_syntax(syntax, expected):
    assert numbering.parse_syntax(syntax) == expected


@pytest.mark.parametrize(
    "variables, message",
    [((), "at least one"), ((Var("count", "bold"),), "Invalid format in row 1"), ((Var("class", "upper"),), "row 1")],
)
def test_rejects_invalid_variables(variables, message):
    with pytest.raises(ValueError, match=message):
        numbering.NumberingOptions(variables=variables)


def test_rejects_empty_numbers():
    with pytest.raises(ValueError, match="empty number"):
        numbering.plan_numbers([item(1, 0, 0)], options(Var("space.Name")))


def test_rejects_nonfinite_positions():
    with pytest.raises(ValueError, match="finite"):
        numbering.plan_numbers([item(1, float("nan"), 0)], numbering.NumberingOptions())
