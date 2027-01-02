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
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.root
import ifcopenshell.api.system
import ifcopenshell.util.system
import pytest

import bonsai.tool as tool
from bonsai.bim.module.model.profile import DrawPolylineProfile
from bonsai.bim.module.system.data import SlopeData
from test.bim.bootstrap import NewFile

pytestmark = pytest.mark.model


class MEPNetwork(NewFile):
    def _create_type(self, is_round=True):
        bpy.ops.bim.create_project()
        self.file = ifc_file = tool.Ifc.get()
        ifc_class = "IfcPipeSegmentType" if is_round else "IfcDuctSegmentType"
        self.type = ifcopenshell.api.root.create_entity(ifc_file, ifc_class=ifc_class, predefined_type="RIGIDSEGMENT")
        obj = bpy.data.objects.new("Type", None)
        bpy.context.scene.collection.objects.link(obj)
        tool.Ifc.link(self.type, obj)
        if is_round:
            profile = ifc_file.create_entity("IfcCircleProfileDef", ProfileType="AREA", Radius=0.05)
        else:
            profile = ifc_file.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=0.2, YDim=0.1)
        profile_set = ifcopenshell.api.material.add_material_set(ifc_file, set_type="IfcMaterialProfileSet")
        material = ifcopenshell.api.material.add_material(ifc_file)
        ifcopenshell.api.material.add_profile(ifc_file, profile_set=profile_set, material=material, profile=profile)
        ifcopenshell.api.material.assign_material(
            ifc_file, products=[self.type], type="IfcMaterialProfileSet", material=profile_set
        )

    def _draw(self, *points):
        existing = set(self.file.by_type("IfcFlowSegment"))
        props = tool.Model.get_polyline_props()
        props.insertion_polyline.clear()
        polyline = props.insertion_polyline.add()
        for co in points:
            point = polyline.polyline_points.add()
            point.x, point.y, point.z = co
        operator = SimpleNamespace(relating_type=self.type, is_slight_turn=DrawPolylineProfile.is_slight_turn)
        DrawPolylineProfile.create_profiles_from_polyline(operator, bpy.context)
        return [e for e in self.file.by_type("IfcFlowSegment") if e not in existing]

    def _bend(self, start, end):
        bpy.ops.bim.mep_add_bend(start_segment_id=start.id(), end_segment_id=end.id())
        return tool.System.find_bridging_fitting(start, end)

    def _edit(self, element, **kwargs):
        tool.Blender.select_and_activate_single_object(bpy.context, tool.Ifc.get_object(element))
        return bpy.ops.bim.edit_mep_slope(**kwargs)

    def _slope(self, element):
        slope = tool.System.get_segment_slope(tool.Ifc.get_object(element))
        return None if slope is None else round(slope * 100, 3)

    def _axis(self, element):
        axis = tool.Model.get_flow_segment_axis(tool.Ifc.get_object(element))
        return [tuple(round(co, 3) + 0.0 for co in point) for point in axis]

    def _assert_connected(self, *elements):
        """Every connected port is where the port it is connected to is."""
        total = 0
        for element in elements:
            for port in tool.System.get_ports(element):
                if connected_port := tool.System.get_connected_port(port):
                    a, b = (tool.System.get_port_world_position(p) for p in (port, connected_port))
                    assert (a - b).length < 1e-3
                    total += 1
        return total


class TestDrawSlopedSegments(MEPNetwork):
    def test_a_change_of_slope_straight_on_connects_at_the_joint(self):
        self._create_type()
        first, second = self._draw((0, 0, 3), (5, 0, 2.95), (10, 0, 2.85))
        assert self._axis(first) == [(0, 0, 3), (5, 0, 2.95)]
        assert self._axis(second) == [(5, 0, 2.95), (10, 0, 2.85)]
        assert self._assert_connected(first, second) == 2

    def test_continuing_straight_on_at_the_same_slope(self):
        self._create_type()
        first, second = self._draw((0, 0, 3), (5, 0, 2.95), (10, 0, 2.9))
        assert self._assert_connected(first, second) == 2


class TestBendBetweenSlopedSegments(MEPNetwork):
    def test_round_segments_that_turn_in_plan(self):
        self._create_type()
        (first,) = self._draw((0, 0, 3), (2, 0, 2.98))
        (second,) = self._draw((2.5, 0.5, 2.97), (2.5, 3, 2.945))
        bend = self._bend(first, second)
        assert self._assert_connected(bend) == 2
        assert (self._slope(first), self._slope(second)) == (-1, -1)

    @pytest.mark.parametrize("is_round", (True, False))
    def test_mitred_segments(self, is_round):
        self._create_type(is_round=is_round)
        first, second = self._draw((0, 0, 3), (4, 0, 3), (4, 4, 3))
        assert self._assert_connected(self._bend(first, second)) == 2


class TestEditMEPSlope(MEPNetwork):
    def test_a_single_segment_keeps_its_anchor_and_its_plan_length(self):
        self._create_type()
        (segment,) = self._draw((0, 0, 3), (2, 0, 3))
        self._edit(segment, slope=-2, anchor="START")
        assert self._axis(segment) == [(0, 0, 3), (2, 0, 2.96)]
        self._edit(segment, slope=1, anchor="END")
        assert self._axis(segment) == [(0, 0, 2.94), (2, 0, 2.96)]
        end_port = max(tool.System.get_ports(segment), key=lambda p: tool.System.get_port_world_position(p).x)
        assert round(tool.System.get_port_world_position(end_port).z, 3) == 2.96

    def test_mitred_neighbours_are_lowered_with_the_segment(self):
        self._create_type()
        first, second, third = self._draw((0, 0, 3), (2, 0, 3), (2, 2, 3), (4, 2, 3))
        self._edit(first, slope=-2, anchor="START", scope="SEGMENT")
        assert [self._slope(e) for e in (first, second, third)] == [-2, 0, 0]
        assert self._axis(third)[1] == (4, 2, 2.96)
        assert second in ifcopenshell.util.system.get_connected_to(first) + ifcopenshell.util.system.get_connected_from(
            first
        )

    @pytest.mark.parametrize("is_round", (True, False))
    def test_a_run_gets_a_continuous_grade(self, is_round):
        self._create_type(is_round)
        run = self._draw((0, 0, 3), (2, 0, 3), (2, 2, 3), (4, 2, 3))
        self._edit(run[0], slope=-1, anchor="START", scope="RUN")
        assert [self._slope(e) for e in run] == [-1, -1, -1]
        assert self._axis(run[-1])[1] == (4, 2, 2.94)

    def test_a_run_anchored_at_its_end_rises_towards_its_start(self):
        self._create_type()
        run = self._draw((0, 0, 3), (2, 0, 3), (2, 2, 3), (4, 2, 3))
        self._edit(run[-1], slope=-1, anchor="END", scope="RUN")
        assert [self._slope(e) for e in run] == [-1, -1, -1]
        assert self._axis(run[0])[0] == (0, 0, 3.06)

    def test_bends_are_recreated_and_a_riser_absorbs_the_drop(self):
        self._create_type()
        (first,) = self._draw((0, 0, 3), (2, 0, 3))
        (second,) = self._draw((2.5, 0.5, 3), (2.5, 3, 3))
        (riser,) = self._draw((2.5, 3.5, 2.5), (2.5, 3.5, 1))
        bend = self._bend(first, second)
        self._bend(second, riser)
        system = ifcopenshell.api.system.add_system(self.file, ifc_class="IfcDistributionSystem")
        ifcopenshell.api.system.assign_system(self.file, products=[bend], system=system)

        self._edit(first, slope=-2, anchor="START", scope="RUN")

        assert [self._slope(e) for e in (first, second, riser)] == [-2, -2, None]
        assert self._axis(riser)[1] == (2.5, 3.5, 1)
        bends = [tool.System.find_bridging_fitting(*pair) for pair in ((first, second), (second, riser))]
        assert self._assert_connected(first, second, riser, *bends) == 8
        assert len(self.file.by_type("IfcPipeFitting")) == 2
        assert ifcopenshell.util.system.get_element_systems(bends[0]) == [system]
        assert bpy.context.active_object == tool.Ifc.get_object(first)

    def test_a_riser_that_is_too_short_refuses_the_edit(self):
        self._create_type()
        (first,) = self._draw((0, 0, 3), (2, 0, 3))
        (riser,) = self._draw((2.5, 0, 2.5), (2.5, 0, 2.4))
        self._bend(first, riser)
        axis = self._axis(first)
        with pytest.raises(RuntimeError, match="too short"):
            self._edit(first, slope=-20, anchor="START")
        assert self._axis(first) == axis

    def _connect_terminal(self, segment, x):
        bpy.ops.mesh.primitive_cube_add(size=0.2, location=(x, 0, 3))
        obj = bpy.context.active_object
        bpy.ops.bim.assign_class(ifc_class="IfcSanitaryTerminal", predefined_type="SINK", userdefined_type="")
        terminal = tool.Ifc.get_entity(obj)
        port = ifcopenshell.api.system.add_port(self.file, element=terminal)
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=port, matrix=obj.matrix_world, is_si=True)
        segment_port = min(
            tool.System.get_ports(segment), key=lambda p: abs(tool.System.get_port_world_position(p).x - x)
        )
        ifcopenshell.api.system.connect_port(self.file, port1=segment_port, port2=port)
        return terminal

    def test_equipment_is_not_moved(self):
        self._create_type()
        (segment,) = self._draw((0, 0, 3), (2, 0, 3))
        self._connect_terminal(segment, 2)
        with pytest.raises(RuntimeError, match="would have to move"):
            self._edit(segment, slope=-2, anchor="START")
        assert self._axis(segment) == [(0, 0, 3), (2, 0, 3)]
        self._edit(segment, slope=-2, anchor="END")
        assert self._axis(segment) == [(0, 0, 3.04), (2, 0, 3)]

    def test_a_closed_loop_refuses_the_edit(self):
        self._create_type()
        run = self._draw((0, 0, 3), (2, 0, 3), (2, 2, 3), (0, 2, 3))
        ports = [
            min(tool.System.get_ports(e), key=lambda p: tool.System.get_port_world_position(p).x)
            for e in (run[0], run[-1])
        ]
        ifcopenshell.api.system.connect_port(self.file, port1=ports[0], port2=ports[1])
        with pytest.raises(RuntimeError, match="closed loop"):
            self._edit(run[1], slope=-2, anchor="START")
        assert [self._slope(e) for e in run] == [0, 0, 0]

    def test_a_vertical_segment_cannot_be_edited(self):
        self._create_type()
        (segment,) = self._draw((0, 0, 3), (0, 0, 1))
        with pytest.raises(RuntimeError, match="vertical"):
            self._edit(segment, slope=-2)


class TestSlopeData(MEPNetwork):
    def _load(self, *points):
        (segment,) = self._draw(*points)
        tool.Blender.select_and_activate_single_object(bpy.context, tool.Ifc.get_object(segment))
        SlopeData.load()
        return SlopeData.data["slope"]

    def test_run(self):
        self._create_type()
        assert self._load((0, 0, 3), (2, 0, 2.96)) == "-2.00% (1:50)"
        assert self._load((0, 0, 3), (2, 0, 3)) == "Flat"
        assert self._load((0, 0, 3), (0, 0, 1)) == "Vertical"
