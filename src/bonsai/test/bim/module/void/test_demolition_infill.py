# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026 Ryan Schultz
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

# This file was generated with the assistance of an AI coding tool.

import bpy
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.shape
import ifcopenshell.util.unit
import numpy as np
import pytest

import bonsai.tool as tool
from bonsai.bim.module.void import demolition_infill as subject
from test.bim.bootstrap import NewFile


def create_wall_with_opening():
    """A 2 m cube wall at the origin, with a 1 x 3 x 1 m opening through its middle in Y."""
    bpy.ops.bim.create_project()
    bpy.ops.mesh.primitive_cube_add(size=2)
    bpy.ops.bim.assign_class(ifc_class="IfcWall")
    wall_obj = bpy.data.objects["IfcWall/Cube"]
    bpy.ops.mesh.primitive_cube_add(size=1)
    opening_obj = bpy.context.active_object
    opening_obj.scale = (1, 3, 1)
    bpy.ops.object.transform_apply(scale=True)
    wall_obj.select_set(True)
    opening_obj.select_set(True)
    bpy.context.view_layer.objects.active = wall_obj
    bpy.ops.bim.add_opening()
    wall = tool.Ifc.get_entity(wall_obj)
    opening = wall.HasOpenings[0].RelatedOpeningElement
    return wall_obj, wall, opening


def move_opening(opening, x):
    """Move an opening x metres along X."""
    matrix = ifcopenshell.util.placement.get_placement(opening.ObjectPlacement)
    matrix[0, 3] += x / ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
    ifcopenshell.api.geometry.edit_object_placement(tool.Ifc.get(), product=opening, matrix=matrix, is_si=False)


def get_world_bounds(element):
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    shape = ifcopenshell.geom.create_shape(settings, element)
    verts = ifcopenshell.util.shape.get_vertices(shape.geometry)
    return np.round(verts.min(axis=0), 3), np.round(verts.max(axis=0), 3)


class TestAddInfill(NewFile):
    def test_the_infill_is_the_piece_of_the_host_the_opening_removes(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        assert infill.is_a("IfcWall")
        lower, upper = get_world_bounds(infill)
        assert lower.tolist() == [-0.5, -1.0, -0.5]
        assert upper.tolist() == [0.5, 1.0, 0.5]

    def test_the_infill_is_existing_and_demolished_and_linked_to_its_opening(self, common_statuses):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        status = ifcopenshell.util.element.get_pset(infill, "Pset_WallCommon", "Status")
        assert sorted(status) == ["DEMOLISH", "EXISTING"]
        assert subject.get_infill(opening) == infill
        assert subject.get_host_infills(wall) == [infill]
        assert infill.ObjectPlacement.PlacementRelTo == wall.ObjectPlacement
        assert tool.Ifc.get_object(infill)

    def test_adding_twice_keeps_one_infill(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        assert subject.add_infill(opening) == infill
        assert len(subject.get_host_infills(wall)) == 1


class TestUpdateInfill(NewFile):
    def test_the_infill_follows_a_moved_opening_when_the_host_is_recut(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        move_opening(opening, 0.25)
        tool.Geometry.recut_host(wall_obj, tool.Geometry.get_active_representation(wall_obj))
        lower, upper = get_world_bounds(infill)
        assert lower[0] == -0.25 and upper[0] == 0.75

    def test_the_infill_follows_an_opening_edited_through_a_body_reload(self):
        # Edit Openings reloads the host with reload_body_representation, not recut_host
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        move_opening(opening, 0.25)
        tool.Model.reload_body_representation(wall_obj)
        lower, upper = get_world_bounds(infill)
        assert lower[0] == -0.25 and upper[0] == 0.75

    def test_an_unchanged_reload_keeps_the_infill_body(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        body = subject.get_body(infill)
        tool.Model.reload_body_representation(wall_obj)
        assert subject.get_body(infill) == body

    def test_update_reloads_an_infill_whose_object_is_missing(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        bpy.data.objects.remove(tool.Ifc.get_object(infill))
        assert not tool.Ifc.get_object(infill)
        bpy.ops.bim.update_demolition_infills()
        assert tool.Ifc.get_object(infill)

    def test_a_rebuild_leaves_only_the_infill_body(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        ifc = tool.Ifc.get()
        axis_context = ifcopenshell.util.representation.get_context(ifc, "Model", "Axis", "GRAPH_VIEW")
        if axis_context is None:
            axis_context = subject.get_body(infill).ContextOfItems
        axis = ifc.createIfcShapeRepresentation(axis_context, "Axis", "Curve2D", [])
        ifcopenshell.api.geometry.assign_representation(ifc, product=infill, representation=axis)
        move_opening(opening, 0.25)
        tool.Model.reload_body_representation(wall_obj)
        representations = infill.Representation.Representations
        assert [(r.RepresentationIdentifier, r.RepresentationType) for r in representations] == [("Body", "CSG")]

    def test_removing_the_opening_removes_its_infill(self):
        wall_obj, wall, opening = create_wall_with_opening()
        infill_id = subject.add_infill(opening).id()
        bpy.ops.bim.remove_opening(opening_id=opening.id())
        with pytest.raises(RuntimeError):
            tool.Ifc.get().by_id(infill_id)
        assert subject.get_host_infills(wall) == []


class TestInfillIsNotParametric(NewFile):
    def test_wall_tools_do_not_treat_an_infill_as_a_layered_wall(self):
        # Otherwise Shift+G (recalculate_wall) rebuilds it as a full length wall
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        assert tool.Model.get_usage_type(infill) is None


class TestInfilledOpeningsStayCut(NewFile):
    def test_the_status_filter_does_not_uncut_an_infilled_opening(self):
        wall_obj, wall, opening = create_wall_with_opening()
        subject.add_infill(opening)
        tool.Sequence.set_hidden_openings({opening})
        assert tool.Sequence._status_hidden_openings == set()

    def test_a_drawing_exclude_does_not_uncut_an_infilled_opening(self):
        wall_obj, wall, opening = create_wall_with_opening()
        subject.add_infill(opening)
        ifc = tool.Ifc.get()
        drawing = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcAnnotation", name="Plan")
        pset = ifcopenshell.api.pset.add_pset(ifc, product=drawing, name="EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"Exclude": "IfcOpeningElement"})
        assert tool.Drawing.get_drawing_excluded_openings(drawing, {wall}, ifc) == set()


def set_status(element, *statuses, pset_name=None):
    pset_name = pset_name or ("Pset_WallCommon" if element.is_a("IfcWall") else "Pset_OpeningElementCommon")
    ifc = tool.Ifc.get()
    pset = ifcopenshell.util.element.get_pset(element, pset_name)
    pset = ifc.by_id(pset["id"]) if pset else ifcopenshell.api.pset.add_pset(ifc, product=element, name=pset_name)
    ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"Status": list(statuses)})


def set_auto_preference(value):
    prefs = tool.Blender.get_addon_preferences()
    original = prefs.auto_demolition_infills
    prefs.auto_demolition_infills = value
    return prefs, original


@pytest.fixture
def auto_infills():
    prefs, original = set_auto_preference(True)
    yield
    prefs.auto_demolition_infills = original


@pytest.fixture
def no_auto_infills():
    prefs, original = set_auto_preference(False)
    yield
    prefs.auto_demolition_infills = original


def use_status_pset(value):
    prefs = tool.Blender.get_addon_preferences()
    original = prefs.demolition_infill_status_pset
    prefs.demolition_infill_status_pset = value
    yield
    prefs.demolition_infill_status_pset = original


@pytest.fixture
def common_statuses():
    yield from use_status_pset("COMMON")


@pytest.fixture
def epset_statuses():
    yield from use_status_pset("EPSET")


@pytest.mark.usefixtures("common_statuses")
class TestAutoInfills(NewFile):
    def test_assigning_existing_to_a_host_with_a_new_opening_adds_an_automatic_infill(self, auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(opening, "NEW")
        bpy.ops.object.select_all(action="DESELECT")
        wall_obj.select_set(True)
        bpy.ops.bim.assign_status(status="EXISTING")
        infill = subject.get_infill(opening)
        assert infill and subject.get_data(infill)["auto"] is True

    def test_unassigning_the_status_removes_the_automatic_infill(self, auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(opening, "NEW")
        bpy.ops.object.select_all(action="DESELECT")
        wall_obj.select_set(True)
        bpy.ops.bim.assign_status(status="EXISTING")
        bpy.ops.bim.assign_status(status="EXISTING", should_unassign_status=True)
        assert subject.get_infill(opening) is None

    def test_an_infill_added_by_hand_is_never_removed_automatically(self, auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        subject.sync_auto_infills([wall])
        assert subject.get_infill(opening) == infill

    def test_a_host_reload_adds_an_automatic_infill(self, auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(wall, "EXISTING")
        set_status(opening, "NEW")
        tool.Model.reload_body_representation(wall_obj)
        assert subject.get_infill(opening)

    def test_removing_an_automatic_infill_by_hand_opts_the_opening_out(self, auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(wall, "EXISTING")
        set_status(opening, "NEW")
        subject.sync_auto_infills([wall])
        bpy.ops.bim.remove_demolition_infill(opening_id=opening.id())
        tool.Model.reload_body_representation(wall_obj)
        assert subject.get_infill(opening) is None
        bpy.ops.bim.add_demolition_infill(opening_id=opening.id())
        assert subject.get_infill(opening)
        assert not subject.get_data(opening).get("suppressed")

    def test_nothing_is_added_when_the_preference_is_off(self, no_auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(wall, "EXISTING")
        set_status(opening, "NEW")
        subject.sync_auto_infills([wall])
        tool.Model.reload_body_representation(wall_obj)
        assert subject.get_infill(opening) is None

    def test_update_applies_the_rule_to_every_opening(self, no_auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(wall, "EXISTING")
        set_status(opening, "NEW")
        bpy.ops.bim.update_demolition_infills()
        assert subject.get_infill(opening)

    def test_update_restores_an_infill_removed_by_hand(self, auto_infills):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(wall, "EXISTING")
        set_status(opening, "NEW")
        subject.sync_auto_infills([wall])
        bpy.ops.bim.remove_demolition_infill(opening_id=opening.id())
        bpy.ops.bim.update_demolition_infills()
        assert subject.get_infill(opening)
        assert not subject.get_data(opening).get("suppressed")


class TestStatusPropertySet(NewFile):
    def test_an_infill_writes_its_status_to_epset_status(self, epset_statuses):
        wall_obj, wall, opening = create_wall_with_opening()
        infill = subject.add_infill(opening)
        assert sorted(ifcopenshell.util.element.get_pset(infill, "EPset_Status", "Status")) == ["DEMOLISH", "EXISTING"]
        assert not ifcopenshell.util.element.get_pset(infill, "Pset_WallCommon")

    def test_the_rule_reads_epset_status(self, auto_infills, epset_statuses):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(opening, "NEW", pset_name="EPset_Status")
        set_status(wall, "EXISTING", pset_name="EPset_Status")
        subject.sync_auto_infills([wall])
        assert subject.get_infill(opening)

    def test_the_rule_reads_the_common_set_when_writing_epset_status(self, auto_infills, epset_statuses):
        # Bonsai's status buttons write to the common set wherever a class has one
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(opening, "NEW")
        set_status(wall, "EXISTING")
        subject.sync_auto_infills([wall])
        status = ifcopenshell.util.element.get_pset(subject.get_infill(opening), "EPset_Status", "Status")
        assert sorted(status) == ["DEMOLISH", "EXISTING"]

    def test_the_rule_reads_epset_status_when_writing_the_common_set(self, auto_infills, common_statuses):
        wall_obj, wall, opening = create_wall_with_opening()
        set_status(opening, "NEW", pset_name="EPset_Status")
        set_status(wall, "EXISTING", pset_name="EPset_Status")
        subject.sync_auto_infills([wall])
        status = ifcopenshell.util.element.get_pset(subject.get_infill(opening), "Pset_WallCommon", "Status")
        assert sorted(status) == ["DEMOLISH", "EXISTING"]
