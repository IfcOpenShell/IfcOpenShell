# This file was generated with the assistance of an AI coding tool.

import math
from types import SimpleNamespace
from unittest import mock

import bpy
import ifcopenshell
import ifcopenshell.api.group
import ifcopenshell.api.root
import ifcopenshell.api.structural
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.structural
import ifcopenshell.util.unit
import pytest
from mathutils import Vector

import bonsai.bim.module.structural.ui as ui
import bonsai.tool as tool
from bonsai.bim.module.structural.data import (
    LoadGroupDecorationData,
    StructuralLoadCasesData,
    StructuralLoadCombinationsData,
    StructuralLoadsData,
    StructuralMemberData,
)
from bonsai.bim.module.structural.decorator import LoadsDecorator
from bonsai.bim.module.structural.operator import PickStructuralLoads, StructuralForceInput, get_load_unit_symbol
from bonsai.bim.module.structural.ui import BIM_PT_structural_loads
from test.bim.bootstrap import NewFile


class TestLoadBoundaryConditions(NewFile):
    def test_filtering_duplicate_names(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifc.createIfcBoundaryNodeCondition(Name="Fixed")
        ifc.createIfcBoundaryNodeCondition(Name="Fixed")
        ifc.createIfcBoundaryNodeCondition(Name="Pinned")
        props = tool.Structural.get_structural_props()
        props.filtered_boundary_conditions = True
        bpy.ops.bim.load_boundary_conditions()
        assert sorted(c.name for c in props.boundary_conditions) == ["Pinned"]


class TestDrawBoundaryConditionEditableUi(NewFile):
    def test_each_attribute_name_has_a_column_of_its_own(self):
        bpy.ops.bim.create_project()
        bpy.ops.bim.load_boundary_conditions()
        bpy.ops.bim.add_boundary_condition(ifc_class="IfcBoundaryNodeCondition")
        layout = mock.MagicMock()
        ui.draw_boundary_condition_editable_ui(layout, tool.Structural.get_structural_props())
        names = [c.kwargs.get("text") for c in layout.split.return_value.label.call_args_list]
        assert "TranslationalStiffnessX" in names
        assert "RotationalStiffnessZ" in names
        # The type dropdown has no label: the name was cut short as its label.
        types = layout.split.return_value.split.return_value.prop.call_args_list
        assert types and all(c.kwargs.get("text") == "" for c in types)


class TestEnableEditingStructuralItemAxis(NewFile):
    def test_starting_square_to_a_member_stood_up_along_its_axis(self):
        bpy.ops.bim.create_project()
        props = tool.Root.get_root_props()
        props.ifc_product, props.ifc_class, props.representation_template = (
            "IfcStructuralItem",
            "IfcStructuralCurveMember",
            "EDGE",
        )
        bpy.ops.bim.add_element(skip_dialog=True)
        member = tool.Ifc.get().by_type("IfcStructuralCurveMember")[0]
        obj = tool.Ifc.get_object(member)
        bpy.context.view_layer.objects.active = obj
        obj.data.vertices[1].co = obj.data.vertices[0].co + Vector((0.0, 0.0, 3.0))
        assert member.Axis.DirectionRatios == (0.0, 0.0, 1.0)  # Now parallel to the member.

        bpy.ops.bim.enable_editing_structural_item_axis()
        empty = tool.Structural.get_object_structural_props(obj).axis_empty
        x, y, z = (empty.matrix_world.col[i].to_3d() for i in range(3))
        assert abs(x.dot(Vector((0.0, 0.0, 1.0)))) == pytest.approx(1.0)
        assert y.length == pytest.approx(1.0)
        assert abs(z.dot(x)) < 1e-6

        bpy.ops.bim.edit_structural_item_axis()
        assert abs(Vector(member.Axis.DirectionRatios).normalized().z) < 1e-6

    def add_member(self) -> tuple:
        props = tool.Root.get_root_props()
        props.ifc_product, props.ifc_class, props.representation_template = (
            "IfcStructuralItem",
            "IfcStructuralCurveMember",
            "EDGE",
        )
        bpy.ops.bim.add_element(skip_dialog=True)
        member = tool.Ifc.get().by_type("IfcStructuralCurveMember")[-1]
        obj = tool.Ifc.get_object(member)
        bpy.context.view_layer.objects.active = obj
        return member, obj

    def test_keeping_the_axis_of_a_member_rotated_as_a_whole(self):
        # Axis is relative to the member's placement, as its edge is, so it turns with the member.
        bpy.ops.bim.create_project()
        member, obj = self.add_member()
        obj.rotation_euler = (0.0, math.radians(90), 0.0)
        obj.location = (2.0, 3.0, 4.0)
        bpy.context.view_layer.update()
        bpy.ops.bim.enable_editing_structural_item_axis()
        empty = tool.Structural.get_object_structural_props(obj).axis_empty
        assert tool.Structural.get_object_structural_props(obj).axis_angle == pytest.approx(0.0)
        # At the edge's start, wherever the member is.
        assert (empty.matrix_world.translation - obj.matrix_world @ obj.data.vertices[0].co).length < 1e-6
        bpy.ops.bim.edit_structural_item_axis()
        assert tuple(Vector(member.Axis.DirectionRatios)) == pytest.approx((0.0, 0.0, 1.0), abs=1e-6)

    def test_projecting_an_axis_nearly_along_the_member(self):
        bpy.ops.bim.create_project()
        member, obj = self.add_member()
        angle = math.radians(1)
        ifcopenshell.api.structural.edit_structural_item_axis(
            tool.Ifc.get(), structural_item=member, axis=(math.cos(angle), 0.0, math.sin(angle))
        )
        bpy.ops.bim.enable_editing_structural_item_axis()
        bpy.ops.bim.edit_structural_item_axis()
        assert tuple(Vector(member.Axis.DirectionRatios)) == pytest.approx((0.0, 0.0, 1.0), abs=1e-6)

    def test_rolling_the_axis_about_the_member(self):
        bpy.ops.bim.create_project()
        member, obj = self.add_member()
        obj.rotation_euler = (0.0, 0.0, math.radians(90))  # Along world Y; the roll is about the member itself.
        bpy.context.view_layer.update()
        bpy.ops.bim.enable_editing_structural_item_axis()
        tool.Structural.get_object_structural_props(obj).axis_angle = 90.0
        bpy.ops.bim.edit_structural_item_axis()
        assert tuple(Vector(member.Axis.DirectionRatios)) == pytest.approx((0.0, -1.0, 0.0), abs=1e-6)


class TestAddCurveItem(NewFile):
    def test_adding_a_curve_member_in_ifc2x3_which_has_no_axis(self):
        tool.Project.get_project_props().export_schema = "IFC2X3"
        bpy.ops.bim.create_project()
        props = tool.Root.get_root_props()
        props.ifc_product, props.ifc_class, props.representation_template = (
            "IfcStructuralItem",
            "IfcStructuralCurveMember",
            "EDGE",
        )
        bpy.ops.bim.add_element(skip_dialog=True)
        assert tool.Ifc.get().by_type("IfcStructuralCurveMember")


class TestLinkingBuildingElements(NewFile):
    def setup_member_and_wall(self) -> tuple[ifcopenshell.entity_instance, ifcopenshell.entity_instance]:
        bpy.ops.bim.create_project()
        props = tool.Root.get_root_props()
        props.ifc_product, props.ifc_class, props.representation_template = (
            "IfcStructuralItem",
            "IfcStructuralSurfaceMember",
            "FACE",
        )
        bpy.ops.bim.add_element(skip_dialog=True)
        member = tool.Ifc.get().by_type("IfcStructuralSurfaceMember")[0]
        mesh = bpy.data.meshes.new("Wall")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 0, 1)], [], [(0, 1, 2)])
        obj = bpy.data.objects.new("Wall", mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.ops.bim.assign_class(obj=obj.name, ifc_class="IfcWall")
        wall = tool.Ifc.get().by_type("IfcWall")[0]
        return member, wall

    def select(self, active, *others):
        bpy.ops.object.select_all(action="DESELECT")
        for element in (active,) + others:
            tool.Ifc.get_object(element).select_set(True)
        bpy.context.view_layer.objects.active = tool.Ifc.get_object(active)

    def test_linking_the_selected_building_element_to_the_active_member(self):
        member, wall = self.setup_member_and_wall()
        self.select(member, wall)
        bpy.ops.bim.assign_structural_building_elements()
        (rel,) = tool.Ifc.get().by_type("IfcRelAssignsToProduct")
        assert rel.RelatingProduct == member
        assert rel.RelatedObjects == (wall,)

    def test_nothing_to_link_without_a_building_element_selected(self):
        member, wall = self.setup_member_and_wall()
        self.select(member)
        assert not bpy.ops.bim.assign_structural_building_elements.poll()
        self.select(wall, member)
        assert not bpy.ops.bim.assign_structural_building_elements.poll()

    def test_not_linking_openings_or_virtual_elements(self):
        member, wall = self.setup_member_and_wall()
        others = []
        for ifc_class in ("IfcOpeningElement", "IfcVirtualElement"):
            obj = bpy.data.objects.new(ifc_class, None)
            bpy.context.scene.collection.objects.link(obj)
            bpy.ops.bim.assign_class(obj=obj.name, ifc_class=ifc_class)
            others.append(tool.Ifc.get_entity(obj))
        self.select(member, *others)
        assert not bpy.ops.bim.assign_structural_building_elements.poll()
        self.select(member, wall, *others)
        bpy.ops.bim.assign_structural_building_elements()
        (rel,) = tool.Ifc.get().by_type("IfcRelAssignsToProduct")
        assert rel.RelatedObjects == (wall,)

    def test_nothing_to_unlink_without_an_active_member(self):
        member, wall = self.setup_member_and_wall()
        ifcopenshell.api.structural.assign_product(tool.Ifc.get(), relating_product=member, related_object=wall)
        self.select(wall)
        assert not bpy.ops.bim.unassign_structural_building_element.poll()
        bpy.context.view_layer.objects.active = None
        assert not bpy.ops.bim.unassign_structural_building_element.poll()

    def test_not_linking_again_what_is_linked_the_other_way_round(self):
        member, wall = self.setup_member_and_wall()
        ifcopenshell.api.structural.assign_product(tool.Ifc.get(), relating_product=wall, related_object=member)
        self.select(member, wall)
        bpy.ops.bim.assign_structural_building_elements()
        assert len(tool.Ifc.get().by_type("IfcRelAssignsToProduct")) == 1

    def test_unlinking_whichever_way_round_it_was_linked(self):
        member, wall = self.setup_member_and_wall()
        ifcopenshell.api.structural.assign_product(tool.Ifc.get(), relating_product=wall, related_object=member)
        self.select(member)
        bpy.ops.bim.unassign_structural_building_element(element=wall.id())
        assert not tool.Ifc.get().by_type("IfcRelAssignsToProduct")

    def test_panel_lists_the_linked_elements(self):
        member, wall = self.setup_member_and_wall()
        ifcopenshell.api.structural.assign_product(tool.Ifc.get(), relating_product=member, related_object=wall)
        self.select(member)
        StructuralMemberData.is_loaded = False
        panel = mock.MagicMock()
        row = panel.layout.row.return_value
        ui.BIM_PT_structural_member_building_elements.draw(panel, bpy.context)
        assert mock.call(text="IfcWall/Wall", icon="OBJECT_DATA") in row.label.mock_calls
        ids = {c.args[0] for c in row.operator.mock_calls if c.args}
        assert {"bim.select_entity", "bim.unassign_structural_building_element"} <= ids


class TestApplyStructuralLoadIFC2X3(NewFile):
    # IFC2X3 has no IfcStructuralLoadCase and no SharedPlacement.
    def add_item(self, ifc_class: str) -> ifcopenshell.entity_instance:
        tool.Structural.get_structural_props().structural_item_class = ifc_class
        bpy.ops.bim.add_structural_item()
        obj = bpy.context.active_object
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        return tool.Ifc.get_entity(obj)

    @pytest.mark.parametrize(
        "ifc_class",
        ["IfcStructuralPointConnection", "IfcStructuralCurveMember", "IfcStructuralSurfaceMember"],
    )
    def test_applying_loads_to_a_new_and_an_existing_load_case(self, ifc_class):
        tool.Project.get_project_props().export_schema = "IFC2X3"
        bpy.ops.bim.create_project()
        item = self.add_item(ifc_class)
        bpy.ops.bim.apply_structural_load(load_group="0", z=-5.0)
        (case,) = tool.Ifc.get().by_type("IfcStructuralLoadGroup")
        assert case.PredefinedType == "LOAD_CASE"
        bpy.ops.bim.apply_structural_load(load_group=str(case.id()), z=-3.0)
        assert len(tool.Ifc.get().by_type("IfcStructuralLoadGroup")) == 1
        activities = [a for rel in case.IsGroupedBy for a in rel.RelatedObjects]
        assert len(activities) == 2
        assert all(a.AssignedToStructuralItem[0].RelatingElement == item for a in activities)
        (model,) = tool.Ifc.get().by_type("IfcStructuralAnalysisModel")
        assert model.LoadedBy == (case,)


class TestStructuralAnalysisModelsIFC2X3(NewFile):
    def test_adding_editing_and_assigning_a_model(self):
        tool.Project.get_project_props().export_schema = "IFC2X3"
        bpy.ops.bim.create_project()
        assert ui.BIM_PT_structural_analysis_models.poll(bpy.context)
        bpy.ops.bim.load_structural_analysis_models()
        bpy.ops.bim.add_structural_analysis_model()
        (model,) = tool.Ifc.get().by_type("IfcStructuralAnalysisModel")
        bpy.ops.bim.set_current_structural_analysis_model(structural_analysis_model=model.id())
        bpy.ops.bim.select_structural_analysis_model_items(structural_analysis_model=model.id())
        (building,) = tool.Ifc.get().by_type("IfcBuilding")
        props = tool.Structural.get_structural_props()
        props.building = str(building.id())
        bpy.ops.bim.assign_structural_analysis_model_to_building(structural_analysis_model=model.id())
        assert model.ServicesBuildings[0].RelatedBuildings == (building,)
        bpy.ops.bim.enable_editing_structural_analysis_model(structural_analysis_model=model.id())
        props.structural_analysis_model_attributes["Name"].string_value = "Frame"
        bpy.ops.bim.edit_structural_analysis_model()
        assert model.Name == "Frame"


class TestStructuralLoadPanelsIFC2X3(NewFile):
    # IFC2X3 types load groups by PredefinedType and has no load configurations.
    class Layout(mock.MagicMock):
        def panel(self, *args, **kwargs):
            return mock.MagicMock(), mock.MagicMock()

    def setup_project(self) -> ifcopenshell.entity_instance:
        tool.Project.get_project_props().export_schema = "IFC2X3"
        bpy.ops.bim.create_project()
        bpy.ops.bim.add_structural_analysis_model()
        (model,) = tool.Ifc.get().by_type("IfcStructuralAnalysisModel")
        bpy.ops.bim.set_current_structural_analysis_model(structural_analysis_model=model.id())
        tool.Structural.get_structural_props().structural_item_class = "IfcStructuralCurveMember"
        bpy.ops.bim.add_structural_item()
        obj = bpy.context.active_object
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        return model

    def draw(self, panel_class) -> None:
        for data in (StructuralLoadCasesData, StructuralLoadCombinationsData, StructuralLoadsData):
            data.is_loaded = False
        panel = mock.MagicMock()
        panel.layout = self.Layout()
        for name in dir(panel_class):
            if name.startswith("draw_"):
                setattr(panel, name, getattr(panel_class, name).__get__(panel))
        assert panel_class.poll(bpy.context)
        panel_class.draw(panel, bpy.context)

    def get_groups(self, predefined_type: str) -> list[ifcopenshell.entity_instance]:
        groups = tool.Ifc.get().by_type("IfcStructuralLoadGroup")
        return [g for g in groups if g.PredefinedType == predefined_type]

    def test_load_cases(self):
        model = self.setup_project()
        bpy.ops.bim.add_structural_load_case()
        (case,) = self.get_groups("LOAD_CASE")
        bpy.ops.bim.add_structural_load_group(load_case=case.id())
        (group,) = self.get_groups("LOAD_GROUP")
        bpy.ops.bim.apply_structural_load(load_group=str(group.id()), z=-2.0)
        bpy.ops.bim.enable_editing_structural_load_case(load_case=case.id())
        bpy.ops.bim.enable_editing_structural_load_group_activities(load_group=group.id())
        self.draw(ui.BIM_PT_structural_load_cases)
        tool.Structural.get_structural_props().load_case_attributes["Name"].string_value = "Wind"
        bpy.ops.bim.edit_structural_load_case()
        assert case.Name == "Wind"
        bpy.ops.bim.duplicate_structural_load_case(load_case=case.id())
        assert len(self.get_groups("LOAD_CASE")) == 2
        bpy.ops.bim.unassign_structural_load_case(load_case=case.id(), structural_analysis_model=model.id())
        assert case not in model.LoadedBy
        bpy.ops.bim.assign_structural_load_case(load_case=case.id(), structural_analysis_model=model.id())
        assert case in model.LoadedBy
        bpy.ops.bim.remove_structural_load_case(load_case=case.id())
        assert len(self.get_groups("LOAD_CASE")) == 1
        self.draw(ui.BIM_PT_structural_load_cases)

    def test_load_combinations(self):
        self.setup_project()
        bpy.ops.bim.add_structural_load_combination()
        (combination,) = self.get_groups("LOAD_COMBINATION")
        bpy.ops.bim.enable_editing_structural_load_combination(load_combination=combination.id())
        self.draw(ui.BIM_PT_structural_load_combinations)
        bpy.ops.bim.edit_structural_load_combination()
        bpy.ops.bim.remove_structural_load_combination(load_combination=combination.id())
        assert not self.get_groups("LOAD_COMBINATION")

    def test_show_loads(self):
        self.setup_project()
        self.draw(ui.BIM_PT_show_structural_activities)

    def test_load_definitions(self):
        self.setup_project()
        bpy.ops.bim.load_structural_loads()
        bpy.ops.bim.add_structural_load(ifc_class="IfcStructuralLoadLinearForce")
        (load,) = tool.Ifc.get().by_type("IfcStructuralLoadLinearForce")
        bpy.ops.bim.enable_editing_structural_load(structural_load=load.id())
        self.draw(ui.BIM_PT_structural_loads)
        bpy.ops.bim.edit_structural_load()
        bpy.ops.bim.remove_structural_load(structural_load=load.id())
        assert not tool.Ifc.get().by_type("IfcStructuralLoadLinearForce")


class TestBoundaryConditionsIFC2X3(NewFile):
    # IFC2X3 gives each stiffness as a plain number, not a choice of a boolean or a measure.
    def setup_project(self) -> None:
        tool.Project.get_project_props().export_schema = "IFC2X3"
        bpy.ops.bim.create_project()
        bpy.ops.bim.add_structural_analysis_model()
        (model,) = tool.Ifc.get().by_type("IfcStructuralAnalysisModel")
        bpy.ops.bim.set_current_structural_analysis_model(structural_analysis_model=model.id())

    def set_values(self, attributes) -> None:
        attributes["LinearStiffnessX"].float_value = -1.0
        attributes["LinearStiffnessZ"].float_value = 5000.0
        attributes["RotationalStiffnessX"].is_null = True

    def test_editing_a_connection_condition(self):
        self.setup_project()
        tool.Structural.get_structural_props().structural_item_class = "IfcStructuralPointConnection"
        bpy.ops.bim.add_structural_item()
        connection = tool.Ifc.get_entity(bpy.context.active_object)
        bpy.ops.bim.add_structural_boundary_condition(connection=connection.id())
        condition = connection.AppliedCondition
        bpy.ops.bim.enable_editing_structural_boundary_condition(boundary_condition=condition.id())
        props = tool.Structural.get_object_structural_props(bpy.context.active_object)
        assert props.boundary_condition_attributes["LinearStiffnessX"].enum_value == "IfcLinearStiffnessMeasure"
        self.set_values(props.boundary_condition_attributes)
        bpy.ops.bim.edit_structural_boundary_condition(connection=connection.id())
        assert condition.LinearStiffnessX == -1.0
        assert condition.LinearStiffnessZ == 5000.0
        assert condition.RotationalStiffnessX is None

    def test_editing_in_the_boundary_conditions_panel(self):
        self.setup_project()
        assert ui.BIM_PT_boundary_conditions.poll(bpy.context)
        bpy.ops.bim.load_boundary_conditions()
        bpy.ops.bim.add_boundary_condition(ifc_class="IfcBoundaryNodeCondition")
        (condition,) = tool.Ifc.get().by_type("IfcBoundaryNodeCondition")
        props = tool.Structural.get_structural_props()
        assert props.active_boundary_condition_id == condition.id()
        self.set_values(props.boundary_condition_attributes)
        bpy.ops.bim.edit_boundary_condition()
        assert condition.LinearStiffnessX == -1.0
        assert condition.LinearStiffnessZ == 5000.0
        assert condition.RotationalStiffnessX is None

    def test_minus_one_is_shown_as_rigid(self):
        # IFC2X3 has no boolean for a rigid stiffness: -1 stands for it, which the panel says.
        self.setup_project()
        bpy.ops.bim.load_boundary_conditions()
        bpy.ops.bim.add_boundary_condition(ifc_class="IfcBoundaryNodeCondition")
        props = tool.Structural.get_structural_props()
        layout = mock.MagicMock()
        ui.draw_boundary_condition_editable_ui(layout, props)
        assert "A stiffness of -1 means rigid" in [c.kwargs.get("text") for c in layout.label.call_args_list]
        layout = mock.MagicMock()
        values = [{"name": "LinearStiffnessX", "value": -1.0, "is_bool": False}]
        values.append({"name": "LinearStiffnessZ", "value": 5000.0, "is_bool": False})
        ui.draw_boundary_condition_read_only_ui(layout, {"attributes": values})
        labels = [c.kwargs.get("text") for c in layout.split.return_value.row.return_value.label.call_args_list]
        assert labels == ["Rigid (-1)", "5000.0"]


class TestToggleStructuralItems(NewFile):
    def add_member(self) -> bpy.types.Object:
        bpy.ops.bim.create_project()
        props = tool.Root.get_root_props()
        props.ifc_product, props.ifc_class, props.representation_template = (
            "IfcStructuralItem",
            "IfcStructuralCurveMember",
            "EDGE",
        )
        bpy.ops.bim.add_element(skip_dialog=True)
        return tool.Ifc.get_object(tool.Ifc.get().by_type("IfcStructuralCurveMember")[0])

    def test_nothing_to_toggle_without_structural_items(self):
        bpy.ops.bim.create_project()
        assert not bpy.ops.bim.toggle_structural_items.poll()
        assert not tool.Structural.are_structural_items_visible()

    def test_showing_and_hiding_the_items_hidden_by_default(self):
        obj = self.add_member()
        assert not tool.Structural.are_structural_items_visible()
        assert not obj.visible_get()
        bpy.ops.bim.toggle_structural_items(is_visible=True)
        assert tool.Structural.are_structural_items_visible()
        assert obj.visible_get()
        bpy.ops.bim.toggle_structural_items(is_visible=False)
        assert not tool.Structural.are_structural_items_visible()
        assert not obj.visible_get()

    def test_showing_loads_shows_the_items_they_are_drawn_on(self):
        obj = self.add_member()
        props = tool.Structural.get_structural_props()
        props.show_loads = True
        assert obj.visible_get()
        props.show_loads = False
        assert obj.visible_get()  # Hiding the loads leaves the items as they are.

    def test_adding_a_structural_item_shows_them(self):
        bpy.ops.bim.create_project()
        bpy.ops.bim.add_structural_item()
        assert tool.Structural.are_structural_items_visible()

    def test_panel_button_shows_the_state_and_toggles_it(self):
        self.add_member()
        panel = mock.MagicMock()
        row = panel.layout.row.return_value
        ui.BIM_PT_structural_analysis_models.draw(panel, bpy.context)
        call = next(c for c in row.operator.mock_calls if c.args[:1] == ("bim.toggle_structural_items",))
        assert call.kwargs["icon"] == "HIDE_ON"
        assert row.operator.return_value.is_visible is True


class TestSelectStructuralAnalysisModelItems(NewFile):
    def add_member(self):
        props = tool.Root.get_root_props()
        props.ifc_product, props.ifc_class, props.representation_template = (
            "IfcStructuralItem",
            "IfcStructuralCurveMember",
            "EDGE",
        )
        bpy.ops.bim.add_element(skip_dialog=True)
        return tool.Ifc.get_entity(bpy.context.active_object)

    def deselect(self):
        for obj in bpy.data.objects:
            obj.select_set(False)

    def selected(self):
        return {tool.Ifc.get_entity(o) for o in bpy.data.objects if o.select_get()}

    def test_selecting_the_items_of_a_model_or_of_none(self):
        bpy.ops.bim.create_project()
        in_model, in_none = self.add_member(), self.add_member()
        ifc_file = tool.Ifc.get()
        model = ifcopenshell.api.structural.add_structural_analysis_model(ifc_file)
        ifcopenshell.api.structural.assign_structural_analysis_model(
            ifc_file, products=[in_model], structural_analysis_model=model
        )

        self.deselect()
        bpy.ops.bim.select_structural_analysis_model_items(structural_analysis_model=model.id())
        assert self.selected() == {in_model}

        self.deselect()
        bpy.ops.bim.select_structural_analysis_model_items(structural_analysis_model=0)
        assert self.selected() == {in_none}


class TestLoadStructuralLoads(NewFile):
    def test_unused_only(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        point = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcStructuralPointConnection")
        used = ifcopenshell.api.structural.add_structural_load(
            ifc, name="Used", ifc_class="IfcStructuralLoadSingleForce"
        )
        ifcopenshell.api.structural.add_structural_load(ifc, name="Unused", ifc_class="IfcStructuralLoadSingleForce")
        activity = ifcopenshell.api.structural.add_structural_activity(
            ifc, applied_load=used, structural_member=point, ifc_class="IfcStructuralPointAction"
        )
        case = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Case")
        ifcopenshell.api.group.assign_group(ifc, products=[activity], group=case)
        props = tool.Structural.get_structural_props()
        props.show_unused_loads_only = True  # Which lists the loads again.
        assert [load.name for load in props.structural_loads] == ["Unused"]
        props.show_unused_loads_only = False
        assert sorted(load.name for load in props.structural_loads) == ["Unused", "Used"]

    def test_clicking_a_load_selects_the_items_it_is_applied_to(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        shared = ifcopenshell.api.structural.add_structural_load(
            ifc, name="Shared", ifc_class="IfcStructuralLoadSingleForce"
        )
        ifcopenshell.api.structural.add_structural_load(ifc, name="Unused", ifc_class="IfcStructuralLoadSingleForce")
        objects = {}
        for name in ("A", "B", "C"):
            element = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcStructuralPointConnection", name=name)
            obj = bpy.data.objects.new(name, None)
            bpy.context.scene.collection.objects.link(obj)
            tool.Ifc.link(element, obj)
            objects[name] = obj
        for name in ("A", "B"):
            ifcopenshell.api.structural.add_structural_activity(
                ifc,
                applied_load=shared,
                structural_member=tool.Ifc.get_entity(objects[name]),
                ifc_class="IfcStructuralPointAction",
            )
        objects["C"].select_set(True)
        bpy.ops.bim.load_structural_loads()
        props = tool.Structural.get_structural_props()
        names = [load.name for load in props.structural_loads]
        props.active_structural_load_index = names.index("Shared")
        assert sorted(obj.name for obj in bpy.context.selected_objects) == ["A", "B"]
        assert bpy.context.view_layer.objects.active in (objects["A"], objects["B"])
        props.active_structural_load_index = names.index("Unused")
        assert sorted(obj.name for obj in bpy.context.selected_objects) == ["A", "B"]  # Kept, as nothing to select.
        bpy.ops.bim.select_structural_load_items(index=names.index("Shared"))
        assert sorted(obj.name for obj in bpy.context.selected_objects) == ["A", "B"]
        objects["C"].select_set(True)  # Clicked again, the same load selects its items again.
        bpy.ops.bim.select_structural_load_items(index=names.index("Shared"))
        assert sorted(obj.name for obj in bpy.context.selected_objects) == ["A", "B"]


class TestLoadConfiguration(NewFile):
    """An RFEM 6 member load: a configuration of a linear force at each end"""

    def setup_configuration(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(ifc)  # Millimetres.
        start = ifc.createIfcStructuralLoadLinearForce(None, 2000.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        end = ifc.createIfcStructuralLoadLinearForce("End", 1500.0, 0.0, -2.5, 0.0, 0.0, 0.0)
        configuration = ifc.createIfcStructuralLoadConfiguration(None, (start, end), ((0.0,), (3500.0,)))
        return ifc, configuration, start, end

    def test_the_data_gives_each_load_its_location_and_values(self):
        ifc, configuration, start, end = self.setup_configuration()
        StructuralLoadsData.load()
        assert StructuralLoadsData.data["configurations"][configuration.id()] == [
            {
                "id": start.id(),
                "name": None,
                "ifc_class": "IfcStructuralLoadLinearForce",
                "location": "0 mm",
                "values": "LinearForceX 2000",
            },
            {
                "id": end.id(),
                "name": "End",
                "ifc_class": "IfcStructuralLoadLinearForce",
                "location": "3500 mm",
                "values": "LinearForceX 1500, LinearForceZ -2.5",
            },
        ]

    def test_a_configuration_without_locations(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        planar = ifc.createIfcStructuralLoadPlanarForce(None, 0.0, 0.0, 0.0)
        configuration = ifc.createIfcStructuralLoadConfiguration(None, (planar,), None)
        StructuralLoadsData.load()
        (part,) = StructuralLoadsData.data["configurations"][configuration.id()]
        assert part["location"] is None
        assert part["values"] == "No values"

    def test_editing_a_configuration_shows_its_loads(self):
        ifc, configuration, start, end = self.setup_configuration()
        # Configurations have no force dialog, so the operator hands them to the Load Definitions panel.
        bpy.ops.bim.edit_structural_load_values(structural_load=configuration.id())
        props = tool.Structural.get_structural_props()
        assert props.active_structural_load_id == configuration.id()
        StructuralLoadsData.load()
        panel = SimpleNamespace(layout=mock.MagicMock(), props=props)
        panel.draw_configuration_ui = lambda parts: BIM_PT_structural_loads.draw_configuration_ui(panel, parts)
        BIM_PT_structural_loads.draw(panel, bpy.context)
        box = panel.layout.box.return_value
        labels = [c.kwargs["text"] for c in box.label.call_args_list + box.row.return_value.label.call_args_list]
        assert labels == [
            "2 Loads in This Configuration",
            "At 0 mm: LinearForce",
            "At 3500 mm: LinearForce End",
            "LinearForceX 2000",
            "LinearForceX 1500, LinearForceZ -2.5",
        ]


class TestShowStructuralLoadCase(NewFile):
    def test_showing_and_hiding_a_load_case(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        model = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
        case = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Case")
        model.LoadedBy = [case]
        LoadGroupDecorationData.is_loaded = False
        props = tool.Structural.get_structural_props()
        props.activity_type = "Action"
        bpy.ops.bim.show_structural_load_case(load_case=case.id())
        assert props.show_loads and props.load_group_to_show == str(case.id())
        # Clicking the open eye of the case shown hides the loads.
        bpy.ops.bim.show_structural_load_case(load_case=case.id())
        assert not props.show_loads

    def test_apply_load_offers_the_load_case_shown_first(self):
        from bonsai.bim.module.structural.operator import get_shown_apply_load_group

        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        model = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
        first = ifcopenshell.api.structural.add_structural_load_case(ifc, name="About B")
        second = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Pair at B")
        model.LoadedBy = [first, second]
        LoadGroupDecorationData.is_loaded = False
        props = tool.Structural.get_structural_props()
        props.activity_type = "Action"
        assert get_shown_apply_load_group(None, bpy.context) is None  # No eye open.
        bpy.ops.bim.show_structural_load_case(load_case=second.id())
        assert get_shown_apply_load_group(None, bpy.context) == str(second.id())
        bpy.ops.bim.show_structural_load_case(load_case=second.id())  # Hidden again.
        assert get_shown_apply_load_group(None, bpy.context) is None


def region(type, x, y, width, height, data=None):
    return SimpleNamespace(type=type, x=x, y=y, width=width, height=height, data=data)


class TestGetViewUnderMouse:
    def get(self, regions, x, y):
        area = SimpleNamespace(type="VIEW_3D", regions=regions)
        context = SimpleNamespace(window=SimpleNamespace(screen=SimpleNamespace(areas=[area])))
        return PickStructuralLoads.get_view_under_mouse(None, context, SimpleNamespace(mouse_x=x, mouse_y=y))

    def test_the_view_of_the_quarter_of_a_quad_view_under_the_mouse(self):
        left, right = region("WINDOW", 0, 0, 100, 100, "left"), region("WINDOW", 100, 0, 100, 100, "right")
        assert self.get([left, right], 150, 50)[1:] == (right, "right")

    def test_not_under_a_sidebar_lying_over_the_view(self):
        view = region("WINDOW", 0, 0, 200, 100, "view")
        sidebar = region("UI", 150, 0, 50, 100)
        assert self.get([view, sidebar], 175, 50) is None
        assert self.get([view, sidebar], 75, 50)[1] is view

    def test_a_hidden_sidebar_takes_nothing(self):
        view = region("WINDOW", 0, 0, 200, 100, "view")
        assert self.get([view, region("UI", 199, 0, 1, 100)], 199, 50)[1] is view


class TestPickLoads:
    def pick(self, x, y):
        LoadsDecorator.shader_info = [{}]
        LoadsDecorator.pickables = [{"tail": (0.0, 0.0, 0.0), "tip": (100.0, 0.0, 0.0), "activity": 7, "info": 0}]
        # Viewed from the front, as if X and Z were the region's x and y.
        project = lambda region, rv3d, point: Vector((point.x, point.z))
        with mock.patch("bonsai.bim.module.structural.decorator.location_3d_to_region_2d", project):
            try:
                return LoadsDecorator.pick(None, None, x, y)
            finally:
                LoadsDecorator.pickables, LoadsDecorator.shader_info = [], []

    def test_an_arrow_within_a_few_pixels(self):
        assert self.pick(60, 5)["activity"] == 7
        assert self.pick(60, 15) is None

    def test_not_at_its_tail_where_its_point_is_selected(self):
        assert self.pick(5, 0) is None

    def test_a_drawing_of_several_lines_anywhere_along_them(self):
        # A line or area load's outline: picked along any of its lines, even at their ends.
        segments = [((0.0, 0.0, 50.0), (100.0, 0.0, 50.0)), ((100.0, 0.0, 50.0), (100.0, 0.0, 0.0))]
        LoadsDecorator.shader_info = [{}]
        pickable = {"tail": segments[0][0], "tip": segments[0][1], "segments": segments, "anywhere": True}
        LoadsDecorator.pickables = [pickable | {"activity": 9, "info": 0}]
        project = lambda region, rv3d, point: Vector((point.x, point.z))
        with mock.patch("bonsai.bim.module.structural.decorator.location_3d_to_region_2d", project):
            try:
                assert LoadsDecorator.pick(None, None, 2, 52)["activity"] == 9
                assert LoadsDecorator.pick(None, None, 103, 20)["activity"] == 9
                assert LoadsDecorator.pick(None, None, 50, 20) is None
            finally:
                LoadsDecorator.pickables, LoadsDecorator.shader_info = [], []

    def test_a_drawing_close_to_its_item_leaves_the_items_edge_to_the_item(self):
        # A small load is drawn a few pixels off its surface's edge: a click on the edge selects the surface.
        outline, edge = ((0.0, 0.0, 4.0), (100.0, 0.0, 4.0)), ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0))
        LoadsDecorator.shader_info = [{}]
        pickable = {"tail": outline[0], "tip": outline[1], "segments": [outline], "anywhere": True}
        LoadsDecorator.pickables = [pickable | {"edges": [edge], "activity": 9, "info": 0}]
        project = lambda region, rv3d, point: Vector((point.x, point.z))
        with mock.patch("bonsai.bim.module.structural.decorator.location_3d_to_region_2d", project):
            try:
                assert LoadsDecorator.pick(None, None, 50, 0) is None
                assert LoadsDecorator.pick(None, None, 50, 2) is None  # Halfway: the item's.
                assert LoadsDecorator.pick(None, None, 50, 3)["activity"] == 9
                assert LoadsDecorator.pick(None, None, 50, 6)["activity"] == 9
            finally:
                LoadsDecorator.pickables, LoadsDecorator.shader_info = [], []


class TestLoadCaseSelfWeight(NewFile):
    def test_edit_and_clear_self_weight(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        load_case = ifc.createIfcStructuralLoadCase(
            GlobalId=ifcopenshell.guid.new(),
            Name="Dead Load",
            PredefinedType="LOAD_CASE",
            ActionType="PERMANENT_G",
            ActionSource="DEAD_LOAD_G",
        )
        props = tool.Structural.get_structural_props()

        bpy.ops.bim.enable_editing_structural_load_case(load_case=load_case.id())
        assert props.load_case_has_self_weight is False
        assert tuple(props.load_case_self_weight) == (0.0, 0.0, -1.0)

        props.load_case_has_self_weight = True
        props.load_case_self_weight = (0.5, 0.0, -1.0)
        bpy.ops.bim.edit_structural_load_case()
        assert list(load_case.SelfWeightCoefficients) == [0.5, 0.0, -1.0]

        bpy.ops.bim.enable_editing_structural_load_case(load_case=load_case.id())
        assert props.load_case_has_self_weight is True
        assert tuple(props.load_case_self_weight) == (0.5, 0.0, -1.0)

        props.load_case_has_self_weight = False
        bpy.ops.bim.edit_structural_load_case()
        assert load_case.SelfWeightCoefficients is None

    def test_a_load_group_typed_load_case_has_no_self_weight(self):
        # RFEM writes load cases as IfcStructuralLoadGroup, which has no SelfWeightCoefficients.
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        load_case = ifc.createIfcStructuralLoadGroup(
            GlobalId=ifcopenshell.guid.new(),
            Name="Q",
            PredefinedType="LOAD_CASE",
            ActionType="VARIABLE_Q",
            ActionSource="LIVE_LOAD_Q",
        )
        StructuralLoadCasesData.load()
        (data,) = StructuralLoadCasesData.data["load_cases"]
        assert data["self_weight"] is None
        assert data["has_self_weight_attribute"] is False
        props = tool.Structural.get_structural_props()
        bpy.ops.bim.enable_editing_structural_load_case(load_case=load_case.id())
        props.load_case_attributes["Name"].string_value = "Imposed"
        bpy.ops.bim.edit_structural_load_case()
        assert load_case.Name == "Imposed"


class TestGetLoadUnitSymbol(NewFile):
    def make_file(self) -> ifcopenshell.file:
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(ifc)  # millimetres
        return ifc

    def test_composing_force_over_length_when_no_load_units_are_declared(self):
        self.make_file()
        assert get_load_unit_symbol("IfcStructuralPointConnection") == "N"
        assert get_load_unit_symbol("IfcStructuralCurveMember") == "N/mm"
        assert get_load_unit_symbol("IfcStructuralSurfaceMember") == "N/mm2"

    def test_using_the_declared_load_units(self):
        ifc = self.make_file()
        bpy.context.scene.unit_settings.system = "METRIC"
        ifcopenshell.api.unit.assign_unit(ifc, units=tool.Unit.add_structural_units())
        assert get_load_unit_symbol("IfcStructuralPointConnection") == "kN"
        assert get_load_unit_symbol("IfcStructuralCurveMember") == "kN/m"
        assert get_load_unit_symbol("IfcStructuralSurfaceMember") == "kN/m2"


class TestForceInputsStartFromZero:
    # Blender fills a dialog with the last values entered unless its properties are SKIP_SAVE: the next load would
    # repeat the last one unnoticed. bpy.ops calls in tests store no last values, so the flags are tested.
    @pytest.mark.parametrize("dialog", ["apply_structural_load", "edit_structural_load_values"])
    def test_force_inputs_are_not_remembered(self, dialog):
        properties = getattr(bpy.ops.bim, dialog).get_rna_type().properties
        names = ("axes", "projected", "x", "y", "z", "moment_x", "moment_y", "moment_z", "load_name")
        assert [n for n in names if not properties[n].is_skip_save] == []


class TestApplyStructuralLoadAxes(NewFile):
    def make_item(self, ifc_class, z_down=False):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        model = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
        if z_down:
            # As RFEM places its models: Z down.
            model.SharedPlacement = ifc.createIfcLocalPlacement(
                None,
                ifc.createIfcAxis2Placement3D(
                    ifc.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                    ifc.createIfcDirection((0.0, 0.0, -1.0)),
                    ifc.createIfcDirection((1.0, 0.0, 0.0)),
                ),
            )
        item = ifcopenshell.api.root.create_entity(ifc, ifc_class=ifc_class)
        ifcopenshell.api.structural.assign_structural_analysis_model(
            ifc, products=[item], structural_analysis_model=model
        )
        obj = bpy.data.objects.new("Item", None)
        bpy.context.scene.collection.objects.link(obj)
        tool.Ifc.link(item, obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        return ifc, item

    def get_activity(self, item):
        return ifcopenshell.util.structural.get_item_activities(item)[0]

    def test_a_force_normal_to_a_surface(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember")
        bpy.ops.bim.apply_structural_load(load_group="0", axes="LOCAL_COORDS", z=-2.0)
        activity = self.get_activity(surface)
        assert activity.GlobalOrLocal == "LOCAL_COORDS"
        assert activity.AppliedLoad.PlanarForceZ == -2.0
        assert activity.AppliedLoad.Name.endswith(" local")

    def test_global_by_default(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember")
        bpy.ops.bim.apply_structural_load(load_group="0", z=-2.0)
        assert self.get_activity(surface).GlobalOrLocal == "GLOBAL_COORDS"

    def test_local_values_are_not_turned_into_the_model_axes(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember", z_down=True)
        bpy.ops.bim.apply_structural_load(load_group="0", axes="LOCAL_COORDS", z=-2.0)
        assert self.get_activity(surface).AppliedLoad.PlanarForceZ == -2.0

    def test_global_values_are_turned_into_the_model_axes(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember", z_down=True)
        bpy.ops.bim.apply_structural_load(load_group="0", axes="GLOBAL_COORDS", z=-2.0)
        assert self.get_activity(surface).AppliedLoad.PlanarForceZ == 2.0

    def test_a_point_connection_takes_global_axes(self):
        ifc, point = self.make_item("IfcStructuralPointConnection")
        bpy.ops.bim.apply_structural_load(load_group="0", axes="LOCAL_COORDS", z=-2.0)
        activity = self.get_activity(point)
        assert activity.GlobalOrLocal == "GLOBAL_COORDS"
        assert not activity.AppliedLoad.Name.endswith(" local")

    def test_editing_a_load_changes_its_axes(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember")
        bpy.ops.bim.apply_structural_load(load_group="0", axes="LOCAL_COORDS", z=-2.0)
        activity = self.get_activity(surface)
        case = str(ifcopenshell.util.structural.get_activity_load_cases(activity)[0].id())
        bpy.ops.bim.edit_structural_load_values(
            activity=activity.id(), load_group=case, initial_load_group=case, axes="GLOBAL_COORDS", z=-3.0
        )
        assert activity.GlobalOrLocal == "GLOBAL_COORDS"
        assert activity.AppliedLoad.PlanarForceZ == -3.0
        assert not activity.AppliedLoad.Name.endswith(" local")

    def test_a_line_load_per_projected_length(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", projected=True, z=-2.0)
        activity = self.get_activity(member)
        assert activity.ProjectedOrTrue == "PROJECTED_LENGTH"
        assert activity.GlobalOrLocal == "GLOBAL_COORDS"
        assert activity.AppliedLoad.Name.endswith(" projected")

    def test_a_line_load_per_true_length_by_default(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", z=-2.0)
        assert self.get_activity(member).ProjectedOrTrue is None

    def test_a_local_line_load_is_per_true_length(self):
        # IFC allows a load per projected length in global axes only.
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", axes="LOCAL_COORDS", projected=True, z=-2.0)
        activity = self.get_activity(member)
        assert activity.ProjectedOrTrue is None
        assert activity.AppliedLoad.Name.endswith(" local")

    def test_an_area_load_per_projected_area(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember")
        bpy.ops.bim.apply_structural_load(load_group="0", projected=True, z=-2.0)
        activity = self.get_activity(surface)
        assert activity.ProjectedOrTrue == "PROJECTED_LENGTH"
        assert activity.GlobalOrLocal == "GLOBAL_COORDS"
        assert activity.AppliedLoad.Name.endswith(" projected")

    def test_a_local_area_load_is_per_true_area(self):
        ifc, surface = self.make_item("IfcStructuralSurfaceMember")
        bpy.ops.bim.apply_structural_load(load_group="0", axes="LOCAL_COORDS", projected=True, z=-2.0)
        activity = self.get_activity(surface)
        assert activity.ProjectedOrTrue is None
        assert activity.AppliedLoad.Name.endswith(" local")

    def test_a_point_load_is_never_projected(self):
        ifc, point = self.make_item("IfcStructuralPointConnection")
        bpy.ops.bim.apply_structural_load(load_group="0", projected=True, z=-2.0)
        assert not self.get_activity(point).AppliedLoad.Name.endswith(" projected")

    def edit_activity(self, activity, **values):
        case = str(ifcopenshell.util.structural.get_activity_load_cases(activity)[0].id())
        bpy.ops.bim.edit_structural_load_values(
            activity=activity.id(), load_group=case, initial_load_group=case, **values
        )

    def test_removing_the_applied_load_being_edited(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", z=-2.0)
        activity = self.get_activity(member)
        load, case = activity.AppliedLoad, ifcopenshell.util.structural.get_activity_load_cases(activity)[0]
        self.edit_activity(activity, remove=True, z=-3.0)
        assert not ifcopenshell.util.structural.get_item_activities(member)
        assert not [o for rel in case.IsGroupedBy for o in rel.RelatedObjects]
        assert load.LinearForceZ == -2.0  # The load definition is kept, unchanged.

    def test_removing_applies_only_to_an_applied_load(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", z=-2.0)
        activity = self.get_activity(member)
        bpy.ops.bim.edit_structural_load_values(structural_load=activity.AppliedLoad.id(), remove=True, z=-3.0)
        assert self.get_activity(member) == activity
        assert activity.AppliedLoad.LinearForceZ == -3.0

    def test_the_remove_choice_is_not_remembered(self):
        properties = bpy.ops.bim.edit_structural_load_values.get_rna_type().properties
        assert properties["remove"].is_skip_save

    def test_editing_a_load_to_per_true_length(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", projected=True, z=-2.0)
        activity = self.get_activity(member)
        self.edit_activity(activity, projected=False, z=-3.0)
        assert activity.ProjectedOrTrue == "TRUE_LENGTH"
        assert not activity.AppliedLoad.Name.endswith(" projected")

    def test_editing_a_load_to_per_projected_length(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", z=-2.0)
        activity = self.get_activity(member)
        self.edit_activity(activity, projected=True, z=-2.0)
        assert activity.ProjectedOrTrue == "PROJECTED_LENGTH"
        assert activity.AppliedLoad.Name.endswith(" projected")

    def test_editing_a_projected_load_into_local_axes(self):
        ifc, member = self.make_item("IfcStructuralCurveMember")
        bpy.ops.bim.apply_structural_load(load_group="0", projected=True, z=-2.0)
        activity = self.get_activity(member)
        self.edit_activity(activity, axes="LOCAL_COORDS", projected=True, z=-2.0)
        assert activity.GlobalOrLocal == "LOCAL_COORDS"
        assert activity.ProjectedOrTrue == "TRUE_LENGTH"

    def drawn_inputs(self, category, applied):
        """The properties and labels the force inputs draw"""
        layout = mock.MagicMock()
        dialog = SimpleNamespace(axes="GLOBAL_COORDS")
        StructuralForceInput.draw_force_inputs(dialog, layout, category, applied=applied)
        props = [c.args[1] for c in layout.prop.call_args_list + layout.row.return_value.prop.call_args_list]
        labels = [c.kwargs["text"] for c in layout.label.call_args_list]
        return props, labels

    @pytest.mark.parametrize("category", ["IfcStructuralCurveMember", "IfcStructuralSurfaceMember"])
    def test_a_load_applied_to_nothing_offers_no_axes(self, category):
        # The axes and ProjectedOrTrue are the applied loads': a load none applies has nowhere to keep them.
        props, labels = self.drawn_inputs(category, applied=False)
        assert "axes" not in props and "projected" not in props
        assert labels == ["Axes are chosen when the load is applied"]
        props, _ = self.drawn_inputs(category, applied=True)
        assert "axes" in props and "projected" in props


class TestApplyingAChosenLoad(NewFile):
    def setup_points(self):
        """D carries a single force in a load case; B and C carry nothing; a curve member M can't take a single force."""
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        case = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Case")
        load = ifcopenshell.api.structural.add_structural_load(
            ifc, name="1300 lbf", ifc_class="IfcStructuralLoadSingleForce"
        )
        objects = {}
        for name, ifc_class in (
            ("B", "IfcStructuralPointConnection"),
            ("C", "IfcStructuralPointConnection"),
            ("D", "IfcStructuralPointConnection"),
            ("M", "IfcStructuralCurveMember"),
        ):
            element = ifcopenshell.api.root.create_entity(ifc, ifc_class=ifc_class, name=name)
            obj = bpy.data.objects.new(name, None)
            bpy.context.scene.collection.objects.link(obj)
            tool.Ifc.link(element, obj)
            objects[name] = obj
        activity = ifcopenshell.api.structural.add_structural_activity(
            ifc,
            applied_load=load,
            structural_member=tool.Ifc.get_entity(objects["D"]),
            ifc_class="IfcStructuralPointAction",
        )
        ifcopenshell.api.group.assign_group(ifc, products=[activity], group=case)
        return ifc, case, load, objects

    def select(self, objects, names, active):
        for obj in bpy.context.scene.objects:
            obj.select_set(obj.name in names)
        bpy.context.view_layer.objects.active = objects[active]

    def test_targets_are_items_that_can_take_the_load_and_lack_it(self):
        ifc, case, load, objects = self.setup_points()
        targets = tool.Structural.get_load_targets(list(objects.values()), load, case)
        assert sorted(t.Name for t in targets) == ["B", "C"]  # Not D, which has it; not M, a curve member.

    def test_applying_skips_an_item_that_has_the_load_already(self):
        ifc, case, load, objects = self.setup_points()
        props = tool.Structural.get_structural_props()
        self.select(objects, {"B", "D"}, "D")
        props.applicable_structural_load_types = "IfcStructuralLoadSingleForce"
        props.applicable_structural_loads = str(load.id())
        bpy.ops.bim.add_structural_activity(load_group=case.id())
        users = [i for i in ifc.get_inverse(load) if i.is_a("IfcStructuralActivity")]
        assert sorted(u.AssignedToStructuralItem[0].RelatingElement.Name for u in users) == ["B", "D"]

    def test_the_picker_follows_the_active_items_load(self):
        ifc, case, load, objects = self.setup_points()
        other = ifcopenshell.api.structural.add_structural_load(
            ifc, name="Other", ifc_class="IfcStructuralLoadSingleForce"
        )
        props = tool.Structural.get_structural_props()
        props.active_load_case_id = case.id()
        self.select(objects, {"D"}, "D")
        props.applicable_structural_load_types = "IfcStructuralLoadSingleForce"
        props.applicable_structural_loads = str(other.id())
        tool.Structural.follow_active_item_load()
        assert props.applicable_structural_loads == str(load.id())
        # An item with no load here leaves the picker alone.
        self.select(objects, {"B"}, "B")
        props.applicable_structural_loads = str(other.id())
        tool.Structural.follow_active_item_load()
        assert props.applicable_structural_loads == str(other.id())


class TestApplyingALineLoadInChosenAxes(NewFile):
    """A line or area load's axes and length are kept on each applied load, so Apply in Applied Loads chooses them"""

    def setup_member(self, load_class="IfcStructuralLoadLinearForce"):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        case = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Case")
        load = ifcopenshell.api.structural.add_structural_load(ifc, name="Load", ifc_class=load_class)
        element = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcStructuralCurveMember", name="M")
        obj = bpy.data.objects.new("M", None)
        bpy.context.scene.collection.objects.link(obj)
        tool.Ifc.link(element, obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        props = tool.Structural.get_structural_props()
        props.applicable_structural_load_types = load_class
        props.applicable_structural_loads = str(load.id())
        return ifc, case, load

    def apply(self, ifc, case, load, **kwargs):
        bpy.ops.bim.add_structural_activity(load_group=case.id(), **kwargs)
        (activity,) = [i for i in ifc.get_inverse(load) if i.is_a("IfcStructuralActivity")]
        return activity

    def test_a_line_load_is_applied_in_global_axes_per_true_length_by_default(self):
        activity = self.apply(*self.setup_member())
        assert (activity.GlobalOrLocal, activity.ProjectedOrTrue) == ("GLOBAL_COORDS", None)

    def test_a_line_load_is_applied_in_local_axes(self):
        activity = self.apply(*self.setup_member(), axes="LOCAL_COORDS")
        assert activity.GlobalOrLocal == "LOCAL_COORDS"

    def test_a_line_load_is_applied_per_projected_length(self):
        activity = self.apply(*self.setup_member(), projected=True)
        assert (activity.GlobalOrLocal, activity.ProjectedOrTrue) == ("GLOBAL_COORDS", "PROJECTED_LENGTH")

    def test_a_load_in_local_axes_is_never_per_projected_length(self):
        # IFC allows a projected length in global axes only.
        activity = self.apply(*self.setup_member(), axes="LOCAL_COORDS", projected=True)
        assert (activity.GlobalOrLocal, activity.ProjectedOrTrue) == ("LOCAL_COORDS", None)

    def test_a_temperature_load_takes_neither(self):
        activity = self.apply(*self.setup_member("IfcStructuralLoadTemperature"), axes="LOCAL_COORDS", projected=True)
        assert (activity.GlobalOrLocal, activity.ProjectedOrTrue) == ("GLOBAL_COORDS", None)

    def draw_apply_button(self, case):
        layout = mock.MagicMock()
        ui.draw_apply_load_button(layout, tool.Structural.get_structural_props(), case.id())
        props_drawn = [c.args[1] for c in layout.mock_calls if c[0].endswith("prop") and len(c.args) > 1]
        return props_drawn, layout.row.return_value.operator.return_value

    def test_the_apply_button_passes_on_the_axes_and_length_chosen(self):
        ifc, case, load = self.setup_member()
        props = tool.Structural.get_structural_props()
        props.apply_load_axes = "GLOBAL_COORDS"
        props.apply_load_projected = True
        props_drawn, op = self.draw_apply_button(case)
        assert props_drawn == ["apply_load_axes", "apply_load_projected"]
        assert (op.axes, op.projected) == ("GLOBAL_COORDS", True)
        props.apply_load_axes = "LOCAL_COORDS"
        props_drawn, op = self.draw_apply_button(case)
        # Per projected length is for global axes only, so it is not offered.
        assert props_drawn == ["apply_load_axes"]
        assert op.axes == "LOCAL_COORDS"

    def test_the_apply_button_offers_no_axes_for_a_temperature_load(self):
        ifc, case, load = self.setup_member("IfcStructuralLoadTemperature")
        props_drawn, op = self.draw_apply_button(case)
        assert props_drawn == []


class TestApplyingAnUnnamedLoad(TestApplyingAChosenLoad):
    """RFEM 6 exports name none of their loads"""

    def setup_points(self):
        ifc, case, load, objects = super().setup_points()
        load.Name = None
        return ifc, case, load, objects

    def test_the_picker_offers_an_unnamed_load_by_its_id(self):
        ifc, case, load, objects = self.setup_points()
        self.select(objects, {"B"}, "B")
        props = tool.Structural.get_structural_props()
        props.applicable_structural_load_types = "IfcStructuralLoadSingleForce"
        assert StructuralLoadCasesData.data["applicable_structural_loads"] == [
            (str(load.id()), f"Unnamed #{load.id()}", "")
        ]
        props.applicable_structural_loads = str(load.id())
        assert StructuralLoadCasesData.chosen_load_id(props) == load.id()


class TestChosenLoadWithNothingToChoose(NewFile):
    def test_there_is_no_chosen_load_when_none_is_of_the_type(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.structural.add_structural_load(ifc, name="F", ifc_class="IfcStructuralLoadSingleForce")
        props = tool.Structural.get_structural_props()
        StructuralLoadCasesData.load()
        # Nothing selected offers only temperature loads, and there are none.
        assert props.applicable_structural_load_types == "IfcStructuralLoadTemperature"
        assert StructuralLoadCasesData.data["applicable_structural_loads"] == []
        assert StructuralLoadCasesData.chosen_load_id(props) is None
        case = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Case")
        with pytest.raises(RuntimeError, match="No structural load of the chosen type"):
            bpy.ops.bim.add_structural_activity(load_group=case.id())


class TestAssigningAStructuralClassToAMesh(NewFile):
    def add_mesh(self, verts, edges=(), faces=(), location=(0.0, 0.0, 0.0)) -> bpy.types.Object:
        mesh = bpy.data.meshes.new("Mesh")
        mesh.from_pydata(verts, edges, faces)
        obj = bpy.data.objects.new("Mesh", mesh)
        obj.location = location
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        return obj

    def assign(self, obj, ifc_class, predefined_type=""):
        bpy.ops.bim.assign_class(obj=obj.name, ifc_class=ifc_class, predefined_type=predefined_type)
        return tool.Ifc.get_entity(obj)

    def topology(self, element):
        representation = ifcopenshell.util.representation.get_representation(
            element, "Model", "Reference", "GRAPH_VIEW"
        )
        assert representation and representation.is_a("IfcTopologyRepresentation")
        assert len(representation.Items) == 1
        return representation.Items[0]

    def world(self, element, point) -> Vector:
        # In metres, as the project's unit is millimetres.
        matrix = ifcopenshell.util.placement.get_placement(element.ObjectPlacement)
        return Vector((matrix @ (*point, 1.0))[:3]) * ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())

    def test_a_vertex_becomes_a_point_connection(self):
        bpy.ops.bim.create_project()
        obj = self.add_mesh([(0.0, 0.0, 0.0)], location=(1.0, 2.0, 3.0))
        element = self.assign(obj, "IfcStructuralPointConnection")
        vertex = self.topology(element)
        assert vertex.is_a("IfcVertexPoint")
        assert self.world(element, vertex.VertexGeometry.Coordinates) == Vector((1.0, 2.0, 3.0))

    def test_an_edge_becomes_a_curve_member_with_an_axis(self):
        bpy.ops.bim.create_project()
        obj = self.add_mesh([(0.0, 0.0, 0.0), (0.0, 0.0, 3.0)], [(0, 1)], location=(1.0, 2.0, 0.0))
        obj.scale = (1.0, 1.0, 2.0)
        element = self.assign(obj, "IfcStructuralCurveMember", "RIGID_JOINED_MEMBER")
        edge = self.topology(element)
        assert edge.is_a("IfcEdge")
        start, end = (self.world(element, v.VertexGeometry.Coordinates) for v in (edge.EdgeStart, edge.EdgeEnd))
        assert (start - Vector((1.0, 2.0, 0.0))).length < 1e-6
        assert (end - Vector((1.0, 2.0, 6.0))).length < 1e-6  # Scaled.
        assert abs(Vector(element.Axis.DirectionRatios).normalized().z) < 1e-6  # Square to the column.

    def test_a_loop_of_four_edges_becomes_a_surface_member(self):
        bpy.ops.bim.create_project()
        verts = [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (2.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
        obj = self.add_mesh(verts, [(0, 1), (2, 3), (1, 2), (3, 0)])
        element = self.assign(obj, "IfcStructuralSurfaceMember", "SHELL")
        face = self.topology(element)
        assert face.is_a("IfcFaceSurface")
        assert len(face.Bounds) == 1
        assert len(face.Bounds[0].Bound.EdgeList) == 4

    def test_faces_with_a_hole_become_a_surface_connection(self):
        bpy.ops.bim.create_project()
        # A grid of 3 by 3 squares without the middle one.
        verts = [(float(x), float(y), 0.0) for y in range(4) for x in range(4)]
        faces = [(4 * y + x, 4 * y + x + 1, 4 * y + x + 5, 4 * y + x + 4) for y in range(3) for x in range(3)]
        del faces[4]
        obj = self.add_mesh(verts, faces=faces)
        element = self.assign(obj, "IfcStructuralSurfaceConnection")
        face = self.topology(element)
        assert face.is_a("IfcFaceSurface")
        assert sorted(len(b.Bound.EdgeList) for b in face.Bounds) == [4, 12]

    @pytest.mark.parametrize(
        "ifc_class, predefined_type, verts, edges, faces",
        [
            ("IfcStructuralPointConnection", "", [(0, 0, 0), (1, 0, 0)], [(0, 1)], []),
            (
                "IfcStructuralCurveMember",
                "RIGID_JOINED_MEMBER",
                [(0, 0, 0), (1, 0, 0), (1, 1, 0)],
                [(0, 1), (1, 2)],
                [],
            ),
            ("IfcStructuralSurfaceMember", "SHELL", [(0, 0, 0), (1, 0, 0), (1, 1, 0)], [(0, 1), (1, 2)], []),
            ("IfcStructuralSurfaceMember", "SHELL", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 1)], [], [(0, 1, 2, 3)]),
        ],
    )
    def test_refusing_a_mesh_that_does_not_fit_the_class(self, ifc_class, predefined_type, verts, edges, faces):
        bpy.ops.bim.create_project()
        obj = self.add_mesh(verts, edges, faces)
        total = len(list(tool.Ifc.get()))
        with pytest.raises(RuntimeError, match=f"Object 'Mesh' .*{ifc_class}"):
            self.assign(obj, ifc_class, predefined_type)
        assert tool.Ifc.get_entity(obj) is None
        assert len(list(tool.Ifc.get())) == total


class TestDuplicateStructuralLoadCase(NewFile):
    def test_duplicating_a_load_case_and_telling_the_callbacks(self):
        from bonsai.bim.module.structural.operator import DuplicateStructuralLoadCase

        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        load_case = ifcopenshell.api.structural.add_structural_load_case(ifc, name="About A")
        calls = []
        callback = lambda original, copy: calls.append((original, copy))
        DuplicateStructuralLoadCase.callbacks.append(callback)
        try:
            bpy.ops.bim.duplicate_structural_load_case(load_case=load_case.id())
        finally:
            DuplicateStructuralLoadCase.callbacks.remove(callback)
        copy = next(c for c in ifc.by_type("IfcStructuralLoadCase") if c != load_case)
        assert copy.Name == "About A (copy)"
        assert calls == [(load_case, copy)]
