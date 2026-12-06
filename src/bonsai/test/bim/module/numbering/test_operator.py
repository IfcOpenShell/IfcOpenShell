# This file was generated with the assistance of an AI coding tool.
import bpy
import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root

import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from bonsai.bim.module.numbering import operator, prop
from bonsai.bim.module.numbering.ui import _counter_start_text
from bonsai.core.numbering_settings import NumberingSettings
from bonsai.tool import numbering, numbering_storage


def test_scope_choices_update_preset_compatible_properties():
    props = bpy.context.scene.BIMNumberingProperties
    original = props.parent_type, props.selected_types, props.attribute_name
    try:
        props.parent_type = "IfcElement"
        props.selected_types = "All"
        assert bpy.ops.bim.toggle_numbering_class(ifc_class="IfcDoor") == {"FINISHED"}
        assert props.selected_types == "IfcDoor"
        bpy.ops.bim.toggle_numbering_class(ifc_class="IfcWindow")
        bpy.ops.bim.toggle_numbering_class(ifc_class="IfcDoor")
        assert props.selected_types == "IfcWindow"
        props.parent_choice = "IfcGridAxis"
        assert props.parent_type == "IfcGridAxis"
        assert props.selected_types == ""
        props.attribute_choice = "Name"
        assert props.attribute_name == "Name"
        props.attribute_choice = "Other"
        assert props.attribute_name == ""
        props.attribute_name = "AxisTag"
        assert props.attribute_choice == "Other"
    finally:
        props.parent_type, props.selected_types, props.attribute_name = original


def test_counter_start_steps_and_accepts_input_in_the_selected_system():
    props = bpy.context.scene.BIMNumberingProperties
    edit = bpy.ops.bim.edit_numbering_start
    original = prop.read_variables(props), props.variables_seeded
    try:
        prop.write_variables(props, [{"syntax": "count"}, {"syntax": "count(class)"}])
        element, class_counter = props.variables[0], props.variables[1]
        element.style = "lower_letter"
        element.start = 25
        assert edit(index=0, step=1) == {"FINISHED"}
        assert _counter_start_text(element.start, element.style) == "z"
        assert edit(index=0, step=1) == {"FINISHED"}
        assert _counter_start_text(element.start, element.style) == "aa"
        assert edit(index=0, value="c") == {"FINISHED"}
        assert element.start == 3

        class_counter.style = "upper_letter"
        assert edit(index=1, value="(AB)") == {"FINISHED"}
        assert class_counter.start == -28
        class_counter.style = "number_ext"
        assert edit(index=1, value="007") == {"FINISHED"}
        assert _counter_start_text(class_counter.start, class_counter.style) == "07"
    finally:
        prop.write_variables(props, original[0])
        props.variables_seeded = original[1]


def test_parts_can_be_added_moved_and_removed():
    props = bpy.context.scene.BIMNumberingProperties
    original = prop.read_variables(props), props.variables_seeded
    syntaxes = lambda: [row.syntax for row in props.variables]
    try:
        props.variables_seeded = False
        assert bpy.ops.bim.add_numbering_variable() == {"FINISHED"}
        props.variables[-1].syntax = "space.Name"
        assert syntaxes() == ["substr({{class}}, 3, 4)", "count(class)", "space.Name"]
        assert bpy.ops.bim.move_numbering_variable(index=2, step=-1) == {"FINISHED"}
        assert syntaxes() == ["substr({{class}}, 3, 4)", "space.Name", "count(class)"]
        assert bpy.ops.bim.move_numbering_variable(index=0, step=-1) == {"CANCELLED"}
        assert bpy.ops.bim.remove_numbering_variable(index=0) == {"FINISHED"}
        assert [v.syntax for v in prop.read_settings(props).options.variables] == ["space.Name", "count(class)"]
    finally:
        prop.write_variables(props, original[0])
        props.variables_seeded = original[1]


def test_class_search_resets_the_scroll_selection_without_changing_the_scope():
    props = bpy.context.scene.BIMNumberingProperties
    original = props.selected_types, props.class_filter, props.class_index
    try:
        props.selected_types = "IfcDoor"
        props.class_index = 2
        props.class_filter = "window"
        assert props.class_index == 0
        assert props.selected_types == "IfcDoor"
    finally:
        props.selected_types, props.class_filter, props.class_index = original


def test_storey_row_updates_and_resets_the_named_storey():
    model = ifcopenshell.file(schema="IFC4")
    storey = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey", name="Roof")
    IfcStore.file = model
    try:
        action = bpy.ops.bim.set_numbering_storey_override
        identifiers = {"storey_id": storey.id(), "storey_guid": storey.GlobalId}
        assert action(index="4", **identifiers) == {"FINISHED"}
        assert numbering_storage.read_storey_overrides(model).values == {storey.id(): 4}
        assert action(reset=True, **identifiers) == {"FINISHED"}
        assert numbering_storage.read_storey_overrides(model).values == {}
    finally:
        IfcStore.file = None


def test_empty_selection_never_starts_an_ifc_transaction():
    model = ifcopenshell.file(schema="IFC4")
    door = ifcopenshell.api.root.create_entity(model, ifc_class="IfcDoor")
    door.Tag = "keep"
    IfcStore.file = model
    try:
        props = bpy.context.scene.BIMNumberingProperties
        props.selected_toggle = True
        props.remove_toggle = True
        previous = len(IfcStore.history)
        assert bpy.ops.bim.assign_numbers() == {"CANCELLED"}
        assert door.Tag == "keep"
        assert len(IfcStore.history) == previous
    finally:
        IfcStore.file = None


def test_structural_scope_includes_foundations_and_load_bearing_elements():
    model = ifcopenshell.file(schema="IFC4")
    pile = ifcopenshell.api.root.create_entity(model, ifc_class="IfcPile")
    load_bearing, partition = [ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall") for _ in range(2)]
    for wall, bearing in ((load_bearing, True), (partition, False)):
        pset = ifcopenshell.api.pset.add_pset(model, product=wall, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"LoadBearing": bearing})

    settings = NumberingSettings(structural_only=True)
    assert set(numbering.collect_duplicate_ids(model, settings)) == {pile.id(), load_bearing.id()}


def test_dialog_uses_opening_selection_and_preserves_it_when_loading_a_preset():
    context = bpy.context
    model = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
    doors = [ifcopenshell.api.root.create_entity(model, ifc_class="IfcDoor") for _ in range(2)]
    objects = [bpy.data.objects.new("Wizard Test Door", None) for _ in doors]
    IfcStore.file = model
    saved = context.scene.BIMNumberingProperties
    original = prop.read_settings(saved)
    original_clear = saved.remove_toggle
    draft = None
    try:
        for obj, door in zip(objects, doors):
            context.scene.collection.objects.link(obj)
            tool.Blender.get_object_bim_props(obj).ifc_definition_id = door.id()
            obj.select_set(False)
            door.Tag = "old"
        objects[0].select_set(True)
        saved.selected_toggle = False
        draft = prop.begin_dialog(context)
        assert draft.selected_toggle
        assert not draft.remove_toggle

        preset = '{"variables":[{"syntax":"count","prefix":"D-"}],"selected_toggle":false,"remove_toggle":true}'
        numbering_storage.write_preset(model, "Doors", preset)
        assert bpy.ops.bim.load_numbering_preset(name="Doors") == {"FINISHED"}
        assert draft.selected_toggle
        assert not draft.remove_toggle
        assert prop.read_settings(saved).options.variables == original.options.variables

        objects[0].select_set(False)
        objects[1].select_set(True)
        assert bpy.ops.bim.assign_numbers(use_dialog=True) == {"CANCELLED"}
        assert [door.Tag for door in doors] == ["old", "old"]
        draft.dialog_page = "REVIEW"
        _, review, _ = operator.calculate_changes(context, draft, selected_names=prop.opening_selection(draft))
        assert [(change.step_id, change.previous, change.resulting) for change in review.changes] == [
            (doors[0].id(), "old", "D-1")
        ]
        assert [(row.previous, row.resulting, row.clear) for row in draft.review_rows] == [("old", "D-1", False)]
        draft.remove_toggle = True
        assert [(row.previous, row.resulting, row.clear) for row in draft.review_rows] == [
            ("old", "—", True),
            ("old", "D-1", False),
        ]
        draft.remove_toggle = False
        assert [door.Tag for door in doors] == ["old", "old"]
        assert bpy.ops.bim.assign_numbers(use_dialog=True) == {"FINISHED"}
        assert [door.Tag for door in doors] == ["D-1", "old"]
    finally:
        if draft is not None:
            prop.end_dialog(context)
        prop.apply_settings(saved, original)
        saved.remove_toggle = original_clear
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        IfcStore.file = None


def test_assign_and_clear_share_ifc_undo_transaction(monkeypatch):
    model = ifcopenshell.file(schema="IFC4")
    files = [ifcopenshell.api.root.create_entity(model, ifc_class="IfcDoor") for _ in range(2)]
    objects = [bpy.data.objects.new("Numbering Test Door", None) for _ in files]
    IfcStore.file = model
    feedback = []
    monkeypatch.setattr(operator, "_report_numbering_history", feedback.append, raising=False)
    try:
        for obj, entity in zip(objects, files):
            bpy.context.scene.collection.objects.link(obj)
            tool.Blender.get_object_bim_props(obj).ifc_definition_id = entity.id()
            obj.select_set(False)
            entity.Tag = "old"
        objects[0].select_set(True)
        props = bpy.context.scene.BIMNumberingProperties
        prop.write_variables(props, [{"syntax": "count"}])
        props.selected_toggle = True
        props.remove_toggle = True
        previous_key = IfcStore.last_transaction
        assert bpy.ops.bim.assign_numbers() == {"FINISHED"}
        assert [entity.Tag for entity in files] == ["1", None]
        numbering_key = IfcStore.last_transaction
        props.attribute_name = "Description"
        IfcStore.undo(until_key=previous_key)
        assert [entity.Tag for entity in files] == ["old", "old"]
        assert feedback == ["IFC Naming and Numbering undone (2 changes)."]
        IfcStore.redo(until_key=numbering_key)
        assert [entity.Tag for entity in files] == ["1", None]
        assert feedback == [
            "IFC Naming and Numbering undone (2 changes).",
            "IFC Naming and Numbering redone (2 changes).",
        ]
    finally:
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        IfcStore.file = None
