# This file was generated with the assistance of an AI coding tool.

from unittest import mock

import bpy
import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.structural
import ifcopenshell.util.element

import bonsai.tool as tool
from test.bim.bootstrap import NewFile


def two_models():
    ifc = ifcopenshell.file(schema="IFC4")
    tool.Ifc.set(ifc)
    ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
    first = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
    first.Name = "Frame A"
    second = ifcopenshell.api.structural.add_structural_analysis_model(ifc)
    second.Name = "Frame B"
    bpy.ops.bim.load_structural_analysis_models()
    props = tool.Structural.get_structural_props()
    props.active_structural_analysis_model_index = [
        m.ifc_definition_id for m in props.structural_analysis_models
    ].index(second.id())
    return ifc, first, second


class TestStructuralAnalysisModelPsets(NewFile):
    def test_offering_the_meshing_template(self):
        from bonsai.bim.module.pset.prop import get_pset_name

        two_models()
        names = [
            item[0]
            for item in get_pset_name(bpy.context.scene.StructuralAnalysisModelPsetProperties, bpy.context)
            if item
        ]
        assert "BBIM_Meshing" in names

    def test_adding_mesh_settings_to_the_highlighted_model(self):
        ifc, first, second = two_models()
        props = bpy.context.scene.StructuralAnalysisModelPsetProperties
        props.pset_name = "BBIM_Meshing"
        bpy.ops.bim.add_pset(obj_type="StructuralAnalysisModel")
        props.properties["MeshSize"].metadata.float_value = 0.5
        props.properties["ElementOrder"].metadata.int_value = 1
        bpy.ops.bim.edit_pset(obj="", obj_type="StructuralAnalysisModel")

        assert not ifcopenshell.util.element.get_pset(first, "BBIM_Meshing")
        pset = ifcopenshell.util.element.get_pset(second, "BBIM_Meshing", should_inherit=False)
        values = {p.Name: p.NominalValue for p in ifc.by_id(pset["id"]).HasProperties}
        assert values["MeshSize"].is_a("IfcPositiveLengthMeasure")
        assert values["MeshSize"].wrappedValue == 0.5
        assert values["ElementOrder"].is_a("IfcInteger")
        assert values["ElementOrder"].wrappedValue == 1

    def test_listing_the_highlighted_models_psets(self):
        from bonsai.bim.module.pset.data import StructuralAnalysisModelPsetsData

        ifc, first, second = two_models()
        pset = ifcopenshell.api.pset.add_pset(ifc, product=first, name="BBIM_Meshing")
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"ElementOrder": 2})
        StructuralAnalysisModelPsetsData.load()
        assert StructuralAnalysisModelPsetsData.data["ifc_definition_id"] == second.id()
        assert StructuralAnalysisModelPsetsData.data["psets"] == []

        props = tool.Structural.get_structural_props()
        props.active_structural_analysis_model_index = [
            m.ifc_definition_id for m in props.structural_analysis_models
        ].index(first.id())
        StructuralAnalysisModelPsetsData.load()
        assert [p["Name"] for p in StructuralAnalysisModelPsetsData.data["psets"]] == ["BBIM_Meshing"]

    def test_showing_the_panel_only_while_the_models_are_listed(self):
        from bonsai.bim.module.pset.ui import BIM_PT_structural_analysis_model_psets

        two_models()
        assert BIM_PT_structural_analysis_model_psets.poll(bpy.context)
        bpy.ops.bim.disable_structural_analysis_model_editing_ui()
        assert not BIM_PT_structural_analysis_model_psets.poll(bpy.context)

    def test_drawing_each_pset_of_the_highlighted_model(self):
        from bonsai.bim.module.pset import ui

        ifc, first, second = two_models()
        pset = ifcopenshell.api.pset.add_pset(ifc, product=second, name="BBIM_Meshing")
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"ElementOrder": 2})
        panel = mock.MagicMock(obj_type="StructuralAnalysisModel")
        with mock.patch.object(ui, "draw_psetqto_ui") as draw_psetqto_ui:
            ui.BIM_PT_structural_analysis_model_psets.draw(panel, bpy.context)
        assert [call.args[1] for call in draw_psetqto_ui.call_args_list] == [pset.id()]
        assert all(call.args[-1] == "StructuralAnalysisModel" for call in draw_psetqto_ui.call_args_list)
