# This file was generated with the assistance of an AI coding tool.

from unittest import mock

import bpy
import ifcopenshell
import ifcopenshell.api.group
import ifcopenshell.api.root
import ifcopenshell.api.structural

import bonsai.bim.module.structural.ui as ui
import bonsai.tool as tool
from test.bim.bootstrap import NewFile


def model_and_groups():
    ifc = ifcopenshell.file(schema="IFC4")
    tool.Ifc.set(ifc)
    ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
    model = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
    finer = ifcopenshell.api.group.add_group(ifc, name="Finer at the joints")
    other = ifcopenshell.api.group.add_group(ifc, name="Other")
    bpy.ops.bim.load_structural_analysis_models()  # The picker offers the highlighted model's choices.
    return ifc, model, finer, other


def grouped(group):
    return [o for rel in group.IsGroupedBy or () for o in rel.RelatedObjects]


class TestAssignGroupToStructuralAnalysisModel(NewFile):
    def test_adding_and_removing_a_group(self):
        ifc, model, finer, other = model_and_groups()
        member = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcStructuralCurveMember")
        ifcopenshell.api.structural.assign_structural_analysis_model(
            ifc, products=[member], structural_analysis_model=model
        )
        props = tool.Structural.get_structural_props()
        props.group = str(finer.id())
        bpy.ops.bim.assign_group_to_structural_analysis_model(structural_analysis_model=model.id())
        assert set(grouped(model)) == {member, finer}

        bpy.ops.bim.unassign_group_from_structural_analysis_model(
            structural_analysis_model=model.id(), group=finer.id()
        )
        assert set(grouped(model)) == {member}
        assert finer in ifc.by_type("IfcGroup")  # The group itself is kept.

    def test_doing_nothing_without_a_group(self):
        ifc = ifcopenshell.file(schema="IFC4")
        tool.Ifc.set(ifc)
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        model = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
        bpy.ops.bim.assign_group_to_structural_analysis_model(structural_analysis_model=model.id())
        assert not ifc.by_type("IfcRelAssignsToGroup")

    def test_offering_only_plain_groups_not_in_the_model(self):
        from bonsai.bim.module.structural.data import StructuralAnalysisModelsData
        from bonsai.bim.module.structural.prop import get_groups

        ifc, model, finer, other = model_and_groups()
        ifcopenshell.api.group.assign_group(ifc, products=[finer], group=model)
        ifcopenshell.api.structural.add_structural_load_group(ifc, name="Dead")
        props = tool.Structural.get_structural_props()
        StructuralAnalysisModelsData.is_loaded = False
        assert [item[0] for item in get_groups(props, bpy.context)] == [str(other.id())]

    def test_panel_lists_the_models_groups(self):
        from bonsai.bim.module.structural.data import StructuralAnalysisModelsData

        ifc, model, finer, other = model_and_groups()
        ifcopenshell.api.group.assign_group(ifc, products=[finer], group=model)
        StructuralAnalysisModelsData.is_loaded = False
        StructuralAnalysisModelsData.load()
        panel = mock.MagicMock()
        panel.props = tool.Structural.get_structural_props()
        ui.BIM_PT_structural_analysis_models.draw_groups(panel)
        row = panel.layout.box.return_value.row.return_value
        assert mock.call(text="Finer at the joints") in row.label.mock_calls
        ids = {c.args[0] for c in row.operator.mock_calls if c.args}
        assert {
            "bim.unassign_group_from_structural_analysis_model",
            "bim.assign_group_to_structural_analysis_model",
        } <= ids
