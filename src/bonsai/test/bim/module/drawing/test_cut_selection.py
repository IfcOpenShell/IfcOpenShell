# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

from unittest import mock

import numpy as np
import pytest

import bonsai.tool as tool
from bonsai.bim.module.drawing import cut_selection


@pytest.mark.parametrize("point, area", [((1, 1), 8), ((3, 1.5), 8), ((5, 1), None), ((-1, -1), None)])
def test_area_is_of_everything_that_is_cut(point, area):
    square = [[(0, 0), (4, 0), (4, 2)], [(0, 0), (0, 2), (4, 2)]]  # One of each winding.
    assert cut_selection.get_area_at(np.array(square, float), np.array(point)) == area


def test_nothing_is_cut():
    assert cut_selection.get_area_at(np.empty((0, 3, 2)), np.array((0, 0))) is None


class Object:
    def __init__(self, is_annotation=False):
        self.is_annotation = is_annotation
        self.is_selected = False

    def select_set(self, value):
        self.is_selected = value


@pytest.mark.parametrize(
    "mode, previous, picked, expected",
    [
        ("SET", ["floor", "door"], ["floor"], ["wall"]),
        ("SET", ["door"], [], ["wall"]),
        ("SET", ["door"], ["note"], ["note"]),
        ("ADD", ["door"], ["door", "floor"], ["door", "wall"]),
        ("ADD", ["door"], ["door", "note"], ["door", "note"]),
        ("SUB", ["door", "wall"], ["door", "wall"], ["door"]),
        ("SUB", ["door", "wall", "floor"], ["door", "wall"], ["door", "floor"]),
        ("TOGGLE", ["door"], ["door", "floor"], ["door", "wall"]),
        ("TOGGLE", ["door", "wall"], ["door", "wall", "floor"], ["door"]),
    ],
)
def test_what_is_cut_replaces_what_blender_picked(mode, previous, picked, expected):
    objects = {name: Object(name == "note") for name in ("wall", "floor", "door", "note")}
    selected = [objects[name] for name in picked]
    for obj in selected:
        obj.select_set(True)
    context = mock.Mock(selected_objects=selected)
    context.view_layer.objects.active = objects["door"]
    element = mock.Mock()
    element.is_a.return_value = True
    with (
        mock.patch.object(cut_selection, "find_cut_object", return_value=objects["wall"]),
        mock.patch.object(tool.Ifc, "get_entity", side_effect=lambda obj: element if obj.is_annotation else None),
    ):
        cut_selection.select_cut_object(context, (0, 0), [objects[name] for name in previous], mode)
    assert [name for name, obj in objects.items() if obj.is_selected] == sorted(expected, key=list(objects).index)
