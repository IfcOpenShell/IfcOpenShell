# This file was generated with the assistance of an AI coding tool.
from types import SimpleNamespace

import bpy
import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root

import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from bonsai.bim.module.numbering import operator, prop, ui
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
        assert syntaxes() == ["class", "count(class)", "space.Name"]
        default = props.variables[0]
        assert default.text_slice == "to_end"
        assert default.text_start == 4
        assert default.suffix == "-"
        assert bpy.ops.bim.move_numbering_variable(index=2, step=-1) == {"FINISHED"}
        assert syntaxes() == ["class", "space.Name", "count(class)"]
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
        assert props.class_index == -1
        assert props.selected_types == "IfcDoor"
    finally:
        props.selected_types, props.class_filter, props.class_index = original


def test_all_classes_can_exclude_one_without_losing_filtered_rows(monkeypatch):
    context = bpy.context
    model = ifcopenshell.file(schema="IFC4")
    monkeypatch.setattr(tool.Ifc, "get", lambda: model)
    monkeypatch.setattr(
        numbering, "get_class_counts", lambda *args, **kwargs: {"IfcDoor": 2, "IfcWall": 3, "IfcWindow": 1}
    )
    draft = prop.begin_dialog(context)
    toggle = bpy.ops.bim.toggle_numbering_class
    try:
        assert toggle(ifc_class="All") == {"FINISHED"}
        assert prop.read_settings(draft).selected_types == ("All",)
        draft.class_filter = "wall"
        assert toggle(ifc_class="IfcWall") == {"FINISHED"}
        assert prop.read_settings(draft).selected_types == ("IfcDoor", "IfcWindow")

        assert toggle(ifc_class="") == {"FINISHED"}
        assert toggle(ifc_class="IfcWall") == {"FINISHED"}
        assert prop.read_settings(draft).selected_types == ("IfcWall",)
    finally:
        prop.end_dialog(context)


def test_class_checkbox_matches_the_active_scope():
    icons = []

    class Row:
        def row(self):
            return self

        def operator(self, identifier, **kwargs):
            icons.append(kwargs["icon"])
            return SimpleNamespace()

        def label(self, **kwargs):
            pass

    for selected_types in ("All", "IfcDoor", ""):
        data = SimpleNamespace(selected_types=selected_types)
        item = SimpleNamespace(name="IfcDoor", count=3)
        ui.BIM_UL_numbering_classes.draw_item(None, None, Row(), data, item, 0, None, "", 0)
    assert icons == ["CHECKBOX_HLT", "CHECKBOX_HLT", "CHECKBOX_DEHLT"]


def test_common_pset_label_keeps_the_existing_preset_value():
    state = bpy.context.scene.BIMNumberingProperties
    original = state.pset_name
    try:
        state.pset_name = "Common"
        assert state.pset_choice == "Common Pset per class"
        state.pset_choice = "Pset_DoorCommon"
        assert state.pset_name == "Pset_DoorCommon"
        state.pset_choice = "Common Pset per class"
        assert prop.read_settings(state).pset_name == "Common"
        suggestions = dict(prop._pset_search(state, bpy.context, "common"))
        assert "Pset_DoorCommon" in suggestions["Common Pset per class"]
    finally:
        state.pset_name = original


def test_value_format_popup_stages_changes_until_confirmed(monkeypatch):
    row = SimpleNamespace(
        syntax="Name",
        text_format="original",
        text_slice="full",
        text_start=1,
        text_end=1,
        round_to=0.0,
        keep_uppercase_letters=False,
    )
    monkeypatch.setattr(prop, "get_properties", lambda context: SimpleNamespace(variables=[row]))
    monkeypatch.setattr(prop, "scope_entities", lambda state, context: ())
    context = SimpleNamespace(
        window_manager=SimpleNamespace(invoke_props_dialog=lambda operator, **kwargs: {"RUNNING_MODAL"})
    )
    reasons = []
    popup = SimpleNamespace(index=0, report=lambda level, message: reasons.append(message))
    assert ui.EditNumberingValueFormat.invoke(popup, context, None) == {"RUNNING_MODAL"}
    popup.text_format = "upper"
    popup.keep_uppercase_letters = True
    assert row.text_format == "original"
    assert not row.keep_uppercase_letters
    assert ui.EditNumberingValueFormat.execute(popup, context) == {"FINISHED"}
    assert row.text_format == "upper"
    assert row.keep_uppercase_letters


def test_value_picker_and_pset_suggestions_use_all_scope_objects(monkeypatch):
    model = ifcopenshell.file(schema="IFC4")
    door = ifcopenshell.api.root.create_entity(model, ifc_class="IfcDoor", name="Door A")
    wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall", name="Wall A")
    door.Tag, wall.Tag = "D1", "W1"
    for element in (door, wall):
        common = ifcopenshell.api.pset.add_pset(model, product=element, name="DoorWallData")
        mixed = 12.26 if element == door else "12.26"
        ifcopenshell.api.pset.edit_pset(model, pset=common, properties={"Number": "A", "Mixed": mixed})
    door_only = ifcopenshell.api.pset.add_pset(model, product=door, name="DoorOnly")
    ifcopenshell.api.pset.edit_pset(model, pset=door_only, properties={"Reference": "D"})
    door_schema = ifcopenshell.api.pset.add_pset(model, product=door, name="Pset_DoorCommon")
    ifcopenshell.api.pset.edit_pset(model, pset=door_schema, properties={"IsExternal": True})
    monkeypatch.setattr(prop, "scope_entities", lambda state, context: (door, wall))
    monkeypatch.setattr(tool.Ifc, "get", lambda: model)
    suggestions = list(ui._value_suggestions((door, wall)))
    assert any(choice.syntax == "Name" and "2/2" in choice.label for choice in suggestions)
    assert any(choice.syntax == "DoorOnly.Reference" and "1/2" in choice.label for choice in suggestions)
    queries = [choice.syntax for choice in suggestions]
    assert queries[:8] == [
        "count",
        "count(class)",
        "count(type)",
        "class",
        "class",
        "Name",
        "Tag",
        "class",
    ]
    assert queries.index("DoorWallData.Number") < queries.index("count(storey)") < queries.index("DoorOnly.Reference")
    matches = prop._pset_search(SimpleNamespace(), None, "Door")
    assert [name for name, _ in matches].index("DoorWallData") < [name for name, _ in matches].index("DoorOnly")
    assert "created" in dict(matches)["DoorOnly"]
    assert "IfcWall" in dict(matches)["Pset_DoorCommon"]
    assert numbering.get_value_format_types((door, wall), "DoorWallData.Mixed") == {"text", "decimal"}
    storage = SimpleNamespace(pset_name="DoorWallData", custom_pset_name="")
    fields = prop._property_search(storage, None, "")
    assert fields[0][0] == "Number"
    assert "Requires an IFC text property" in dict(fields)["Mixed"]
    storage.pset_name = "Pset_DoorCommon"
    assert "IfcWall" in dict(prop._property_search(storage, None, ""))["IsExternal"]

    variable = SimpleNamespace(
        syntax="Name", text_format="upper", text_slice="full", text_start=1, text_end=1, prefix="[", suffix="]"
    )
    state = SimpleNamespace(variables=[variable], dialog_model="")
    monkeypatch.setattr(prop, "get_properties", lambda context: state)
    picker = SimpleNamespace(index=0, draft_model="", query="", suggestion_index=0, _loading=False)
    picker._suggestions = suggestions
    for label, syntax, text_slice in (
        ("DoorOnly.Reference", "DoorOnly.Reference", "full"),
        ("First letter of the IFC class", "class", "range"),
        ("IFC class without the Ifc prefix", "class", "to_end"),
    ):
        picker.query = label
        assert ui.PickNumberingValue.execute(picker, None) == {"FINISHED"}
        assert variable.syntax == syntax
        assert variable.text_slice == text_slice
        assert (variable.text_format, variable.prefix, variable.suffix) == ("upper", "[", "]")


def test_value_discovery_yields_between_elements():
    model = ifcopenshell.file(schema="IFC4")
    wall = model.create_entity("IfcWall", Name="Sample wall")
    scan = ui._value_suggestions((wall,), incremental=True)
    first = next(scan)
    assert first.syntax == "count"
    for item in scan:
        if item is None:
            break
    else:
        raise AssertionError("The scan must yield after visiting an IFC element.")
    assert any(item.syntax == "Name" for item in scan)


def test_review_attribute_choices_do_not_rescan_scope(monkeypatch):
    context = bpy.context
    state = context.window_manager.BIMNumberingDraft
    model = ifcopenshell.file(schema="IFC4")
    wall = model.create_entity("IfcWall")
    monkeypatch.setattr(tool.Ifc, "get", lambda: model)
    state.dialog_model = str(id(model))
    calls = []

    def scope(state, context):
        calls.append(state.selected_types)
        return (wall,)

    monkeypatch.setattr(prop, "scope_entities", scope)
    try:
        prop.refresh_review_attributes(state, context)
        assert any(item[0] == "Tag" for item in prop._attribute_items(state, context))
        assert any(item[0] == "Description" for item in prop._attribute_items(state, context))
        assert len(calls) == 1
    finally:
        prop.end_dialog(context)


def test_storage_searches_reuse_results_while_typing(monkeypatch):
    context = bpy.context
    state = context.window_manager.BIMNumberingDraft
    model = ifcopenshell.file(schema="IFC4")
    wall = model.create_entity("IfcWall")
    custom = ifcopenshell.api.pset.add_pset(model, product=wall, name="TestNumbering")
    ifcopenshell.api.pset.edit_pset(model, pset=custom, properties={"Number": "W-1"})
    monkeypatch.setattr(tool.Ifc, "get", lambda: model)
    state.dialog_model = str(id(model))
    state.pset_name = "TestNumbering"
    calls = []

    def scope(state, context):
        calls.append(state.selected_types)
        return (wall,)

    monkeypatch.setattr(prop, "scope_entities", scope)
    try:
        assert "TestNumbering" in dict(prop._pset_search(state, context, "Test"))
        assert "TestNumbering" in dict(prop._pset_search(state, context, "Numbering"))
        assert "Number" in dict(prop._property_search(state, context, "Num"))
        assert "Number" in dict(prop._property_search(state, context, "Number"))
        assert len(calls) == 2
    finally:
        prop.end_dialog(context)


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
