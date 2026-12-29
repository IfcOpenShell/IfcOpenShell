# This file was generated with the assistance of an AI coding tool.

from unittest import mock

import bpy
import ifcopenshell
import ifcopenshell.api.group
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.structural
import ifcopenshell.util.element
import ifcopenshell.util.structural
import pytest

import bonsai.bim.module.structural.ui as ui
import bonsai.bim.schema
import bonsai.tool as tool
from test.bim.bootstrap import NewFile


def combination_and_groups():
    ifc = ifcopenshell.file(schema="IFC4")
    tool.Ifc.set(ifc)
    ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
    dead = ifcopenshell.api.structural.add_structural_load_case(ifc, name="Dead")
    combination = ifcopenshell.api.structural.add_structural_load_combination(ifc, name="ULS 1")
    ifcopenshell.api.structural.assign_structural_load_combination(
        ifc, load_case=dead, load_combination=combination, factor=1.35
    )
    bow = ifcopenshell.api.group.add_group(ifc, name="Columns bowed")
    other = ifcopenshell.api.group.add_group(ifc, name="Other")
    bpy.ops.bim.enable_editing_structural_load_combination(load_combination=combination.id())
    return ifc, dead, combination, bow, other


def grouped(group):
    return [o for rel in group.IsGroupedBy or () for o in rel.RelatedObjects]


class TestStructuralLoadCombinationPsets(NewFile):
    def test_offering_the_second_order_template_on_combinations_only(self):
        from bonsai.bim.module.pset.prop import get_pset_name

        combination_and_groups()
        names = [
            item[0]
            for item in get_pset_name(bpy.context.scene.StructuralLoadCombinationPsetProperties, bpy.context)
            if item
        ]
        assert "BBIM_SecondOrder" in names
        assert "BBIM_Imperfection" not in names  # It does nothing there, only on a group the combination groups.

        psetqto = bonsai.bim.schema.ifc.psetqto
        on_groups = [p.Name for p in psetqto.get_applicable("IfcGroup", pset_only=True)]
        assert "BBIM_Imperfection" in on_groups
        assert "BBIM_SecondOrder" not in on_groups
        on_cases = [p.Name for p in psetqto.get_applicable("IfcStructuralLoadCase", "LOAD_CASE", pset_only=True)]
        assert "BBIM_SecondOrder" not in on_cases

    def test_adding_second_order_settings_to_the_combination_being_edited(self):
        ifc, dead, combination, bow, other = combination_and_groups()
        props = bpy.context.scene.StructuralLoadCombinationPsetProperties
        props.pset_name = "BBIM_SecondOrder"
        bpy.ops.bim.add_pset(obj_type="StructuralLoadCombination")
        props.properties["Enabled"].metadata.bool_value = True
        props.properties["SwayX"].metadata.float_value = 0.005
        props.properties["BucklingMode"].metadata.int_value = 2
        props.properties["BucklingAmplitude"].metadata.float_value = 0.01
        bpy.ops.bim.edit_pset(obj="", obj_type="StructuralLoadCombination")

        pset = ifcopenshell.util.element.get_pset(combination, "BBIM_SecondOrder", should_inherit=False)
        values = {p.Name: p.NominalValue for p in ifc.by_id(pset["id"]).HasProperties}
        assert values["Enabled"].is_a("IfcBoolean") and values["Enabled"].wrappedValue is True
        assert values["SwayX"].is_a("IfcRatioMeasure")
        assert values["SwayX"].wrappedValue == pytest.approx(0.005)  # Blender's floats are 32-bit
        assert values["BucklingMode"].is_a("IfcInteger") and values["BucklingMode"].wrappedValue == 2
        assert values["BucklingAmplitude"].is_a("IfcLengthMeasure")
        assert not ifcopenshell.util.element.get_pset(dead, "BBIM_SecondOrder")

    def test_leaving_out_what_is_not_filled_in(self):
        # A BucklingAmplitude of 0 would be refused, and a sway of 0 is not the same as none.
        ifc, dead, combination, bow, other = combination_and_groups()
        props = bpy.context.scene.StructuralLoadCombinationPsetProperties
        props.pset_name = "BBIM_SecondOrder"
        bpy.ops.bim.add_pset(obj_type="StructuralLoadCombination")
        props.properties["Enabled"].metadata.bool_value = True
        bpy.ops.bim.edit_pset(obj="", obj_type="StructuralLoadCombination")
        pset = ifcopenshell.util.element.get_pset(combination, "BBIM_SecondOrder", should_inherit=False)
        assert [p.Name for p in ifc.by_id(pset["id"]).HasProperties] == ["Enabled"]

    def test_showing_the_panel_only_while_a_combination_is_edited(self):
        from bonsai.bim.module.pset.ui import BIM_PT_structural_load_combination_psets

        combination_and_groups()
        assert BIM_PT_structural_load_combination_psets.poll(bpy.context)
        bpy.ops.bim.disable_editing_structural_load_combination()
        assert not BIM_PT_structural_load_combination_psets.poll(bpy.context)

    def test_drawing_each_pset_of_the_combination(self):
        from bonsai.bim.module.pset import ui as pset_ui

        ifc, dead, combination, bow, other = combination_and_groups()
        pset = ifcopenshell.api.pset.add_pset(ifc, product=combination, name="BBIM_SecondOrder")
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"Enabled": True})
        panel = mock.MagicMock(obj_type="StructuralLoadCombination")
        with mock.patch.object(pset_ui, "draw_psetqto_ui") as draw_psetqto_ui:
            pset_ui.BIM_PT_structural_load_combination_psets.draw(panel, bpy.context)
        assert [call.args[1] for call in draw_psetqto_ui.call_args_list] == [pset.id()]
        assert all(call.args[-1] == "StructuralLoadCombination" for call in draw_psetqto_ui.call_args_list)


class TestAssignGroupToStructuralLoadCombination(NewFile):
    def test_adding_and_removing_a_group_keeps_the_factors(self):
        ifc, dead, combination, bow, other = combination_and_groups()
        props = tool.Structural.get_structural_props()
        props.load_combination_group = str(bow.id())
        bpy.ops.bim.assign_group_to_structural_load_combination(load_combination=combination.id())
        assert set(grouped(combination)) == {dead, bow}
        (rel,) = bow.HasAssignments
        assert rel.is_a() == "IfcRelAssignsToGroup"  # Not given the load case's factor
        assert ifcopenshell.util.structural.get_combination_factors(combination) == {dead: 1.35}

        # Saving the combination keeps the group
        bpy.ops.bim.edit_structural_load_combination()
        assert set(grouped(combination)) == {dead, bow}

        bpy.ops.bim.unassign_group_from_structural_load_combination(load_combination=combination.id(), group=bow.id())
        assert grouped(combination) == [dead]
        assert bow in ifc.by_type("IfcGroup")  # The group itself is kept.

    def test_doing_nothing_without_a_group(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        combination = ifcopenshell.api.structural.add_structural_load_combination(ifc)
        bpy.ops.bim.enable_editing_structural_load_combination(load_combination=combination.id())
        bpy.ops.bim.assign_group_to_structural_load_combination(load_combination=combination.id())
        assert not grouped(combination)

    def test_offering_only_plain_groups_not_in_the_combination(self):
        from bonsai.bim.module.structural.data import StructuralLoadCombinationsData
        from bonsai.bim.module.structural.prop import get_load_combination_groups

        ifc, dead, combination, bow, other = combination_and_groups()
        ifcopenshell.api.group.assign_group(ifc, products=[bow], group=combination)
        StructuralLoadCombinationsData.is_loaded = False
        props = tool.Structural.get_structural_props()
        assert [item[0] for item in get_load_combination_groups(props, bpy.context)] == [str(other.id())]

    def test_panel_lists_the_combinations_groups_and_not_its_load_cases(self):
        from bonsai.bim.module.structural.data import StructuralLoadCombinationsData

        ifc, dead, combination, bow, other = combination_and_groups()
        ifcopenshell.api.group.assign_group(ifc, products=[bow], group=combination)
        StructuralLoadCombinationsData.is_loaded = False
        StructuralLoadCombinationsData.load()
        (data,) = StructuralLoadCombinationsData.data["load_combinations"]
        assert data["group_ids"] == [bow.id()]
        panel = mock.MagicMock()
        panel.props = tool.Structural.get_structural_props()
        ui.BIM_PT_structural_load_combinations.draw_groups_ui(panel, data)
        row = panel.layout.box.return_value.row.return_value
        assert mock.call(text="Columns bowed") in row.label.mock_calls
        assert mock.call(text="Dead") not in row.label.mock_calls
        ids = {c.args[0] for c in row.operator.mock_calls if c.args}
        assert {
            "bim.unassign_group_from_structural_load_combination",
            "bim.assign_group_to_structural_load_combination",
        } <= ids
