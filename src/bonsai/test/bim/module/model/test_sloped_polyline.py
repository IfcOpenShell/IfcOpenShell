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

from types import SimpleNamespace

import bpy
import pytest

import bonsai.tool as tool
from bonsai.bim.module.model.polyline import SlopedPolylineOperator
from test.bim.bootstrap import NewFile

pytestmark = pytest.mark.model


class Operator(SlopedPolylineOperator):
    def __init__(self):
        super().__init__()
        self.input_options = ["D", "A", "X", "Y", "Z"]
        self.input_ui = tool.Polyline.create_input_ui(input_options=self.input_options)
        self.snapping_points = [{"type": "Plane"}]
        self.reports = []

    def report(self, level, message):
        self.reports.append(message)


def key(type, value="PRESS", ascii=""):
    return SimpleNamespace(type=type, value=value, ascii=ascii, shift=False, mouse_region_x=0, mouse_region_y=0)


class TestSlopedPolylineOperator(NewFile):
    def _operator(self, points, mouse, mode="FREE", slope=1.0):
        props = tool.Model.get_model_props()
        props.mep_slope_mode = mode
        props.mep_slope = slope
        polyline_props = tool.Model.get_polyline_props()
        polyline_data = polyline_props.insertion_polyline.add()
        for co in points:
            point = polyline_data.polyline_points.add()
            point.x, point.y, point.z = co
        mouse_point = polyline_props.snap_mouse_point.add()
        mouse_point.x, mouse_point.y, mouse_point.z = mouse
        operator = Operator()
        operator.enable_slope()
        operator.refresh_slope(bpy.context)
        return operator

    def _points(self):
        polyline_data = tool.Model.get_polyline_props().insertion_polyline
        return [tuple(round(co, 4) for co in (p.x, p.y, p.z)) for p in polyline_data[0].polyline_points]

    def _type(self, operator, text):
        for character in text:
            operator.handle_keyboard_input(bpy.context, key("NONE", "PRESS", character))

    def test_s_cycles_through_the_slope_modes(self):
        operator = self._operator([(0, 0, 3)], mouse=(10, 0, 0), slope=2)
        slopes, elevations = [], []
        for _ in range(4):
            operator.handle_slope_mode(bpy.context, key("S"))
            slope = operator.tool_state.slope
            slopes.append(slope if slope is None else round(slope, 4))
            elevations.append(round(operator.input_ui.get_number_value("Z"), 4))
        assert slopes == [-0.02, 0.02, 0, None]
        assert elevations[:3] == [2.8, 3.2, 3]

    def test_s_does_nothing_when_the_type_cannot_slope(self):
        operator = self._operator([(0, 0, 3)], mouse=(10, 0, 0))
        operator.can_slope = False
        operator.handle_slope_mode(bpy.context, key("S"))
        assert tool.Model.get_model_props().mep_slope_mode == "FREE"

    def test_the_slope_is_shown_at_the_mouse_point(self):
        self._operator([(0, 0, 3)], mouse=(10, 0, 0), mode="DOWN", slope=1)
        assert round(tool.Model.get_polyline_props().snap_mouse_point[0].z, 4) == 2.9

    def test_typing_a_ratio_sets_the_slope_and_inserts_the_point(self):
        operator = self._operator([(0, 0, 3)], mouse=(10, 0, 0))
        operator.tool_state.is_input_on = True
        operator.input_type = operator.tool_state.input_type = "SLOPE"
        self._type(operator, "-1:50")
        operator.handle_inserting_polyline(bpy.context, key("RET", "RELEASE"))
        assert self._points() == [(0, 0, 3), (10, 0, 2.8)]
        props = tool.Model.get_model_props()
        assert (props.mep_slope_mode, round(props.mep_slope, 4)) == ("DOWN", 2)

    def test_an_invalid_slope_is_reported_and_inserts_nothing(self):
        operator = self._operator([(0, 0, 3)], mouse=(10, 0, 0), mode="DOWN")
        operator.tool_state.is_input_on = True
        operator.input_type = operator.tool_state.input_type = "SLOPE"
        self._type(operator, "1:")
        operator.handle_inserting_polyline(bpy.context, key("RET", "RELEASE"))
        assert self._points() == [(0, 0, 3)]
        assert len(operator.reports) == 1

    def test_tabbing_through_the_slope_does_not_change_the_mode(self):
        operator = self._operator([(0, 0, 3)], mouse=(10, 0, 0))
        operator.tool_state.is_input_on = True
        operator.input_type = operator.tool_state.input_type = "Z"
        for _ in range(2):
            operator.handle_keyboard_input(bpy.context, key("TAB"))
        assert operator.input_type == "D"
        assert tool.Model.get_model_props().mep_slope_mode == "FREE"

    def test_slope_characters_do_not_start_a_distance_input(self):
        operator = self._operator([(0, 0, 3)], mouse=(10, 0, 0))
        self._type(operator, "%")
        assert not operator.tool_state.is_input_on

    def test_a_sloped_loop_is_not_closed(self):
        points = [(0, 0, 3), (10, 0, 2.9), (10, 10, 2.8)]
        operator = self._operator(points, mouse=(0, 10, 0), mode="DOWN")
        operator.handle_inserting_polyline(bpy.context, key("C"))
        assert len(self._points()) == 3
        assert len(operator.reports) == 1

    def test_a_flat_loop_is_closed(self):
        points = [(0, 0, 3), (10, 0, 3), (10, 10, 3)]
        operator = self._operator(points, mouse=(0, 10, 0), mode="FLAT")
        operator.handle_inserting_polyline(bpy.context, key("C"))
        assert self._points()[-1] == (0, 0, 3)
