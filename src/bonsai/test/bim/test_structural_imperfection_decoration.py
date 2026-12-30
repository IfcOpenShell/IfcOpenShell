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

import math
from unittest import mock

import bpy
import ifcopenshell.api.group
import ifcopenshell.api.pset
import ifcopenshell.api.structural
import numpy as np
import pytest

import bonsai.tool as tool
from bonsai.bim.module.structural.data import LoadGroupDecorationData
from bonsai.bim.module.structural.load_decoration_data import ShaderInfo
from test.bim.bootstrap import NewIfc

pytestmark = pytest.mark.structural


def add_item(ifc_class, template):
    props = tool.Root.get_root_props()
    props.ifc_product = "IfcStructuralItem"
    props.ifc_class = ifc_class
    props.representation_template = template
    bpy.ops.bim.add_element("INVOKE_DEFAULT", skip_dialog=True)
    return tool.Ifc.get_entity(bpy.context.active_object)


class TestImperfectionsAreDrawn(NewIfc):
    def column(self, **settings):
        """A column standing on a support, in an analysis model loaded by a combination with settings"""
        ifc_file = tool.Ifc.get()
        member = add_item("IfcStructuralCurveMember", "EDGE")
        member.Axis = ifc_file.createIfcDirection((0.0, 0.0, 1.0))
        obj = tool.Ifc.get_object(member)
        # Stood up from its edge along x: the edge's end rises above its start.
        obj.rotation_euler = (0.0, -math.pi / 2, 0.0)
        bpy.context.view_layer.update()
        self.start, self.end = (np.array(obj.matrix_world @ v.co) for v in obj.data.vertices)
        if self.start[2] > self.end[2]:
            self.start, self.end = self.end, self.start
        support = add_item("IfcStructuralPointConnection", "VERTEX")
        tool.Ifc.get_object(support).location = self.start
        bpy.context.view_layer.update()
        support.AppliedCondition = ifc_file.createIfcBoundaryNodeCondition(
            TranslationalStiffnessX=ifc_file.createIfcBoolean(True)
        )

        combination = ifcopenshell.api.structural.add_structural_load_combination(ifc_file, name="ULS 1")
        pset = ifcopenshell.api.pset.add_pset(ifc_file, product=combination, name="BBIM_SecondOrder")
        ifcopenshell.api.pset.edit_pset(ifc_file, pset=pset, properties=settings)
        model = ifcopenshell.api.structural.add_structural_analysis_model(ifc_file)
        ifcopenshell.api.group.assign_group(ifc_file, products=[member, support], group=model)
        model.LoadedBy = [combination]
        LoadGroupDecorationData.is_loaded = False
        props = tool.Structural.get_structural_props()
        props.activity_type = "Action"
        props.load_group_to_show = str(combination.id())
        props.imperfection_scale = 10.0
        return member, combination

    def bow(self, combination, member, **settings):
        ifc_file = tool.Ifc.get()
        group = ifcopenshell.api.group.add_group(ifc_file, name="Bowed")
        pset = ifcopenshell.api.pset.add_pset(ifc_file, product=group, name="BBIM_Imperfection")
        ifcopenshell.api.pset.edit_pset(ifc_file, pset=pset, properties=settings)
        ifcopenshell.api.group.assign_group(ifc_file, products=[member], group=group)
        ifcopenshell.api.group.assign_group(ifc_file, products=[group], group=combination)

    def draw(self):
        with (
            mock.patch("bonsai.bim.module.structural.load_decoration_data.DecorationShader"),
            mock.patch.object(ShaderInfo, "get_force_units"),
            mock.patch.object(ShaderInfo, "add_polyline") as add_polyline,
        ):
            info = ShaderInfo()
            info.update()
        return info, [[np.array(p) for p in call.args[0]] for call in add_polyline.call_args_list]

    def test_sway_inclines_the_structure_from_its_lowest_support(self):
        self.column(Enabled=True, SwayX=1 / 200)
        info, lines = self.draw()
        assert len(lines) == 1
        height = self.end[2] - self.start[2]
        drawn = sorted(lines[0], key=lambda p: p[2])
        assert drawn[0] == pytest.approx(self.start, abs=1e-5)
        assert drawn[-1] == pytest.approx(self.end + np.array((height / 200 * 10, 0, 0)), abs=1e-5)
        assert any(t["text"] == "Sway 1/200 x; imperfections drawn ×10" for t in info.text_info)

    def test_a_bow_is_a_half_sine_wave_along_its_section_axis(self):
        member, combination = self.column(Enabled=True)
        self.bow(combination, member, BowRatio=1 / 300, BowAxis=1)
        info, lines = self.draw()
        assert len(lines) == 1
        rotation = ShaderInfo().get_curve_member_rotation(member)
        length = np.linalg.norm(self.end - self.start)
        middle = (self.start + self.end) / 2
        drawn = min(lines[0], key=lambda p: abs(p[2] - middle[2]))
        assert drawn == pytest.approx(middle + rotation[:, 2] * length / 300 * 10, abs=1e-5)
        ends = sorted(lines[0], key=lambda p: p[2])
        assert ends[0] == pytest.approx(self.start, abs=1e-5)
        assert ends[-1] == pytest.approx(self.end, abs=1e-5)
        assert any(t["text"] == "Bow 1/300 L, axis 1" for t in info.text_info)

    def test_axis_2_is_x_cross_1(self):
        member, combination = self.column(Enabled=True)
        self.bow(combination, member, BowRatio=1 / 300, BowAxis=2)
        _, lines = self.draw()
        rotation = ShaderInfo().get_curve_member_rotation(member)
        length = np.linalg.norm(self.end - self.start)
        middle = (self.start + self.end) / 2
        drawn = min(lines[0], key=lambda p: abs(p[2] - middle[2]))
        across = np.cross(rotation[:, 0], rotation[:, 2])
        assert drawn == pytest.approx(middle + across * length / 300 * 10, abs=1e-5)

    def test_nothing_is_drawn_for_a_combination_analysed_to_first_order(self):
        self.column(Enabled=False, SwayX=1 / 200)
        info, lines = self.draw()
        assert lines == []
        assert not any("Sway" in t["text"] for t in info.text_info)

    def test_fitted_the_largest_move_is_a_twentieth_of_the_structure(self):
        self.column(Enabled=True, SwayX=1 / 200)
        tool.Structural.get_structural_props().imperfection_scale = 0.0
        _, lines = self.draw()
        height = self.end[2] - self.start[2]
        top = max(lines[0], key=lambda p: p[2])
        assert top[0] - self.end[0] == pytest.approx(0.05 * height, abs=1e-5)
