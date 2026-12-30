# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.
#
# This file was generated with the assistance of an AI coding tool.

import xml.etree.ElementTree as ET

import pytest

from bonsai.bim.module.drawing.sheeter import SVG, VIEW_TITLE_OFFSET_Y, SheetBuilder

pytestmark = pytest.mark.drawing


def _make_layout(
    titleblock_width: float = 841.0,
    items: list[tuple[str, float, float, float, float, float]] | None = None,
) -> ET.Element:
    root = ET.Element(f"{SVG}svg")

    titleblock = ET.SubElement(root, f"{SVG}g", {"data-type": "titleblock"})
    ET.SubElement(
        titleblock,
        f"{SVG}image",
        {"x": "0", "y": "0", "width": str(titleblock_width), "height": "594"},
    )

    for data_type, x, y, width, height, title_height in items or []:
        group = ET.SubElement(root, f"{SVG}g", {"data-type": data_type})
        image_type = "foreground" if data_type == "drawing" else "content"
        ET.SubElement(
            group,
            f"{SVG}image",
            {
                "data-type": image_type,
                "x": str(x),
                "y": str(y),
                "width": str(width),
                "height": str(height),
            },
        )
        ET.SubElement(
            group,
            f"{SVG}image",
            {
                "data-type": "view-title",
                "x": str(x),
                "y": str(y + height + VIEW_TITLE_OFFSET_Y),
                "width": "50",
                "height": str(title_height),
            },
        )

    return root


def test_empty_sheet_with_only_titleblock_returns_default_position():
    layout = _make_layout(titleblock_width=841.0)
    assert SheetBuilder().next_drawing_location(layout, 100.0) == [30.0, 30.0]


def test_ignores_titleblock_and_unrelated_or_untyped_groups():
    layout = _make_layout(titleblock_width=841.0)
    untyped = ET.SubElement(layout, f"{SVG}g")
    ET.SubElement(untyped, f"{SVG}image", {"x": "30", "y": "30", "width": "200", "height": "100"})
    custom = ET.SubElement(layout, f"{SVG}g", {"data-type": "custom"})
    ET.SubElement(custom, f"{SVG}image", {"x": "240", "y": "30", "width": "200", "height": "100"})
    assert SheetBuilder().next_drawing_location(layout, 100.0) == [30.0, 30.0]


def test_places_next_item_after_schedule():
    layout = _make_layout(items=[("schedule", 30.0, 30.0, 300.0, 100.0, 10.0)])
    assert SheetBuilder().next_drawing_location(layout, 100.0) == [340.0, 30.0]


def test_places_next_item_after_reference():
    layout = _make_layout(items=[("reference", 30.0, 30.0, 200.0, 120.0, 10.0)])
    assert SheetBuilder().next_drawing_location(layout, 100.0) == [240.0, 30.0]


@pytest.mark.parametrize(
    ("items", "expected"),
    [
        (
            [
                ("schedule", 30.0, 30.0, 200.0, 100.0, 10.0),
                ("drawing", 240.0, 30.0, 150.0, 100.0, 10.0),
            ],
            [400.0, 30.0],
        ),
        (
            [
                ("drawing", 30.0, 30.0, 150.0, 100.0, 10.0),
                ("schedule", 190.0, 30.0, 200.0, 100.0, 10.0),
            ],
            [400.0, 30.0],
        ),
        (
            [
                ("drawing", 30.0, 30.0, 150.0, 100.0, 10.0),
                ("reference", 190.0, 30.0, 180.0, 90.0, 10.0),
            ],
            [380.0, 30.0],
        ),
        (
            [
                ("reference", 30.0, 30.0, 120.0, 80.0, 10.0),
                ("schedule", 160.0, 30.0, 180.0, 80.0, 10.0),
            ],
            [350.0, 30.0],
        ),
        (
            [
                ("schedule", 30.0, 30.0, 180.0, 80.0, 10.0),
                ("reference", 220.0, 30.0, 120.0, 80.0, 10.0),
            ],
            [350.0, 30.0],
        ),
    ],
)
def test_mixed_items_follow_document_order(items, expected):
    layout = _make_layout(items=items)
    assert SheetBuilder().next_drawing_location(layout, 100.0) == expected


def test_wraps_to_new_row_using_tallest_schedule_and_view_title():
    layout = _make_layout(
        titleblock_width=500.0,
        items=[
            ("schedule", 30.0, 30.0, 150.0, 220.0, 10.0),
            ("drawing", 190.0, 30.0, 200.0, 100.0, 10.0),
        ],
    )
    assert SheetBuilder().next_drawing_location(layout, 150.0) == [30.0, 275.0]


def test_wraps_to_new_row_using_tallest_reference_and_view_title():
    layout = _make_layout(
        titleblock_width=500.0,
        items=[
            ("drawing", 30.0, 30.0, 180.0, 80.0, 10.0),
            ("reference", 220.0, 30.0, 200.0, 180.0, 12.0),
        ],
    )
    assert SheetBuilder().next_drawing_location(layout, 100.0) == [30.0, 237.0]


def test_ignores_unnamespaced_in_progress_drawing_group():
    layout = _make_layout(items=[("schedule", 30.0, 30.0, 200.0, 100.0, 10.0)])
    ET.SubElement(layout, "g", {"data-type": "drawing"})
    assert SheetBuilder().next_drawing_location(layout, 100.0) == [240.0, 30.0]
