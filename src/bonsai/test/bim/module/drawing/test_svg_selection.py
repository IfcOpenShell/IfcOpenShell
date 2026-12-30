# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

from unittest import mock

import pytest

import bonsai.tool as tool
from bonsai.bim.module.drawing.data import DecoratorData, DrawingsData
from bonsai.bim.module.drawing.svg_selection import SelectionOutline


@pytest.mark.parametrize(
    "perspective, has_decorations, has_svg, is_annotation",
    [
        ("CAMERA", True, False, True),
        ("CAMERA", False, True, True),
        ("CAMERA", False, False, False),
        ("PERSP", True, True, False),
    ],
)
def test_annotations_are_outlined_as_drawn_where_they_are_drawn(perspective, has_decorations, has_svg, is_annotation):
    wall, annotation = mock.Mock(type="MESH", mode="OBJECT"), mock.Mock(type="CURVE", mode="OBJECT")
    unselected = mock.Mock(type="CURVE", mode="OBJECT")
    edited, camera = mock.Mock(type="MESH", mode="EDIT"), mock.Mock(type="CAMERA", mode="OBJECT")
    wall.name, annotation.name, unselected.name, edited.name, camera.name = "wall", "note", "other", "edited", "camera"
    context = mock.Mock(selected_objects=[wall, annotation, edited, camera])
    context.region_data.view_perspective = perspective
    element = mock.Mock()
    element.is_a.return_value = True
    props = mock.Mock(should_draw_decorations=has_decorations, should_draw_svg_overlay=has_svg)
    decorators = [(annotation, "decorator"), (unselected, "decorator")]
    with (
        mock.patch.object(tool.Ifc, "get_entity", side_effect=lambda obj: element if obj is annotation else None),
        mock.patch.object(tool.Drawing, "get_document_props", return_value=props),
        mock.patch.object(DrawingsData, "is_loaded", True),
        mock.patch.object(DecoratorData, "is_loaded", True),
        mock.patch.object(DecoratorData, "data", {"object_decorators": decorators}),
    ):
        assert SelectionOutline.get_annotations(context) == ([(annotation, "decorator")] if is_annotation else [])
        assert SelectionOutline.get_objects(context) == ([wall] if is_annotation else [wall, annotation])
