# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2022 Dion Moult <dion@thinkmoult.com>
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

import bpy
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
from mathutils import Vector

import bonsai.core.tool
import bonsai.tool as tool
from bonsai.tool.polyline import Polyline as subject
from test.bim.bootstrap import NewFile


class TestImplementsTool(NewFile):
    def test_run(self):
        assert isinstance(subject(), bonsai.core.tool.Polyline)


class TestValidateInput(NewFile):
    def test_simple_units(self):
        ifc = ifcopenshell.api.project.create_file()
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        unit = ifcopenshell.api.unit.add_si_unit(ifc, unit_type="LENGTHUNIT", prefix=None)
        ifcopenshell.api.unit.assign_unit(ifc, [unit])
        unit_settings = bpy.context.scene.unit_settings
        unit_settings.system = "METRIC"
        assert subject.validate_input("25", "D") == (True, "25.0")
        unit.Prefix = "MILLI"
        unit_settings.length_unit = "MILLIMETERS"
        assert subject.validate_input("25", "D") == (True, "0.025")

        unit_settings.system = "IMPERIAL"
        unit = ifcopenshell.api.unit.add_conversion_based_unit(ifc, name="foot")
        ifcopenshell.api.unit.assign_unit(ifc, [unit])
        assert subject.validate_input("25", "D") == (True, "7.62")
        assert subject.validate_input("25'", "D") == (True, "7.62")
        assert subject.validate_input('25"', "D") == (True, "0.635")

        # Angle.
        assert subject.validate_input("25", "A") == (True, "25.0")


class TestCalculateDistanceAndAngle(NewFile):
    def test_it_does_not_crash_when_distance_is_zero_and_should_round(self, monkeypatch):
        # Regression test for #8597: right after placing the first polyline
        # point, the initial mouse sample can equal the last placed point
        # (distance == 0), e.g. entering the viewport on a YZ plane wall.
        # angle_round_threshold used to only be assigned in the
        # `distance > 0` branch, crashing when should_round reads it here.
        # get_increment_snap_value requires a real 3D viewport rv3d, which
        # is unrelated to this bug, so it's stubbed out for a headless run.
        monkeypatch.setattr(tool.Snap, "get_increment_snap_value", classmethod(lambda cls, context: 1.0))

        polyline_props = tool.Model.get_polyline_props()
        mouse_point = polyline_props.snap_mouse_point.add()
        mouse_point.x, mouse_point.y, mouse_point.z = 0, 0, 0

        tool_state = subject.create_tool_state()
        tool_state.is_input_on = False
        tool_state.use_default_container = False
        tool_state.plane_method = "YZ"

        input_ui = subject.create_input_ui(input_options=["D", "A", "X", "Y", "Z"])

        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state, should_round=True)

        assert input_ui.get_number_value("D") == 0
        assert input_ui.get_number_value("A") == 0


class TestCalculateXYAndZStraightOn(NewFile):
    def _setup(self, points, mouse):
        polyline_props = tool.Model.get_polyline_props()
        polyline_data = polyline_props.insertion_polyline.add()
        for x, y in points:
            point = polyline_data.polyline_points.add()
            point.x, point.y, point.z = x, y, 0
        mouse_point = polyline_props.snap_mouse_point.add()
        mouse_point.x, mouse_point.y, mouse_point.z = mouse[0], mouse[1], 0
        tool_state = subject.create_tool_state()
        tool_state.is_input_on = True
        tool_state.use_default_container = False
        tool_state.plane_method = "XY"
        input_ui = subject.create_input_ui(input_options=["D", "A", "X", "Y", "Z"])
        input_ui.set_value("X", mouse[0])
        input_ui.set_value("Y", mouse[1])
        input_ui.set_value("Z", 0)
        return tool_state, input_ui

    def test_180_degrees_continues_a_diagonal_leg_straight_on(self):
        # Regression test: a typed angle of exactly 180 used to force the direction's x to -1,
        # which is only right for a leg along +X -- a 45 degree leg sent the point the wrong way.
        tool_state, input_ui = self._setup([(0, 0), (10, 10)], mouse=(30, 0))
        for angle in (180, -180):
            input_ui.set_value("D", 5)
            input_ui.set_value("A", angle)
            subject.calculate_x_y_and_z(bpy.context, input_ui, tool_state)
            assert round(input_ui.get_number_value("X"), 6) == round(10 + 5 / 2**0.5, 6)
            assert round(input_ui.get_number_value("Y"), 6) == round(10 + 5 / 2**0.5, 6)

    def test_180_degrees_from_a_single_point_still_goes_along_negative_x(self):
        # The old special case's intended behaviour: with one point, angles are measured from +X.
        tool_state, input_ui = self._setup([(1, 2)], mouse=(1, 2))
        input_ui.set_value("D", 3)
        input_ui.set_value("A", 180)
        subject.calculate_x_y_and_z(bpy.context, input_ui, tool_state)
        assert round(input_ui.get_number_value("X"), 6) == -2
        assert round(input_ui.get_number_value("Y"), 6) == 2


class TestSlopedPolyline(NewFile):
    def _setup(self, points, mouse, slope):
        polyline_props = tool.Model.get_polyline_props()
        if points:
            polyline_data = polyline_props.insertion_polyline.add()
            for co in points:
                point = polyline_data.polyline_points.add()
                point.x, point.y, point.z = co
        mouse_point = polyline_props.snap_mouse_point.add()
        mouse_point.x, mouse_point.y, mouse_point.z = mouse
        tool_state = subject.create_tool_state()
        tool_state.is_input_on = False
        tool_state.use_default_container = False
        tool_state.slope = slope
        input_ui = subject.create_input_ui(input_options=["D", "A", "X", "Y", "Z", "SLOPE"])
        return tool_state, input_ui

    def _get(self, input_ui, *names):
        return tuple(round(input_ui.get_number_value(name), 4) for name in names)

    def test_the_mouse_elevation_is_replaced_by_the_slope(self):
        tool_state, input_ui = self._setup([(0, 0, 3)], mouse=(10, 0, 7), slope=-0.01)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        assert self._get(input_ui, "X", "Y", "Z", "D") == (10, 0, 2.9, 10.0005)

    def test_the_first_point_keeps_its_elevation(self):
        tool_state, input_ui = self._setup([], mouse=(10, 0, 7), slope=-0.01)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        assert self._get(input_ui, "Z") == (7,)

    def test_no_slope_keeps_the_mouse_elevation(self):
        tool_state, input_ui = self._setup([(0, 0, 3)], mouse=(10, 0, 7), slope=None)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        assert self._get(input_ui, "Z") == (7,)

    def test_turns_are_measured_in_plan(self):
        tool_state, input_ui = self._setup([(0, 0, 3), (10, 0, 2)], mouse=(10, 5, 0), slope=-0.1)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        assert self._get(input_ui, "Z") == (1.5,)
        assert abs(input_ui.get_number_value("A")) == 90

    def test_a_typed_distance_is_the_length_along_the_slope(self):
        tool_state, input_ui = self._setup([(0, 0, 3), (10, 0, 2)], mouse=(10, 5, 0), slope=-0.1)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        input_ui.set_value("D", 4)
        subject.calculate_x_y_and_z(bpy.context, input_ui, tool_state)
        x, y, z = (input_ui.get_number_value(axis) for axis in "XYZ")
        assert round(((x - 10) ** 2 + y**2 + (z - 2) ** 2) ** 0.5, 4) == 4
        assert round((z - 2) / y, 4) == -0.1

    def test_drawing_after_a_vertical_drop(self):
        tool_state, input_ui = self._setup([(1, 1, 3), (1, 1, 0)], mouse=(1, 5, 0), slope=-0.02)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        assert self._get(input_ui, "Z") == (-0.08,)
        assert abs(input_ui.get_number_value("A")) == 90

    def test_inserted_points_keep_the_grade_through_a_turn(self):
        tool_state, input_ui = self._setup([(0, 0, 3)], mouse=(10, 0, 0), slope=-0.01)
        for mouse in ((10, 0, 0), (10, 10, 0)):
            mouse_point = tool.Model.get_polyline_props().snap_mouse_point[0]
            mouse_point.x, mouse_point.y, mouse_point.z = mouse
            subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
            subject.insert_polyline_point(input_ui, tool_state)
        points = tool.Model.get_polyline_props().insertion_polyline[0].polyline_points
        assert [round(point.z, 4) for point in points] == [3, 2.9, 2.8]

    def test_the_slope_wins_over_a_locked_xy_plane(self):
        tool_state, input_ui = self._setup([(0, 0, 3)], mouse=(10, 0, 3), slope=-0.01)
        tool_state.plane_method = "XY"
        tool_state.plane_origin = Vector((0, 0, 3))
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        subject.insert_polyline_point(input_ui, tool_state)
        points = tool.Model.get_polyline_props().insertion_polyline[0].polyline_points
        assert round(points[1].z, 4) == 2.9

    def test_the_hud_shows_the_slope_and_the_total_drop(self):
        tool_state, input_ui = self._setup([(0, 0, 3), (10, 0, 2.9)], mouse=(10, 10, 0), slope=-0.02)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        subject.calculate_slope(input_ui)
        assert input_ui.get_formatted_value("SLOPE") == "-2.00%"
        assert self._get(input_ui, "DROP") == (-0.3,)

    def test_the_hud_shows_vertical_legs(self):
        tool_state, input_ui = self._setup([(0, 0, 3)], mouse=(0, 0, 0), slope=None)
        subject.calculate_distance_and_angle(bpy.context, input_ui, tool_state)
        subject.calculate_slope(input_ui)
        assert input_ui.get_formatted_value("SLOPE") == "Vertical"

    def test_typed_slopes(self):
        assert subject.validate_input("-1.5", "SLOPE") == (True, "-1.5")
        assert subject.validate_input("0,5%", "SLOPE") == (True, "0.5")
        assert subject.validate_input("-1:100", "SLOPE") == (True, "-1.0")
        assert subject.validate_input("45°", "SLOPE") == (True, "100.0")
        for invalid in ("", "abc", "1:0", "1:2:3", "nan"):
            assert subject.validate_input(invalid, "SLOPE") == (False, "0")
