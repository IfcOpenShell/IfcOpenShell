# This file was generated with the assistance of an AI coding tool.
from types import SimpleNamespace

import bpy
import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.util.selector
from mathutils import Matrix

from bonsai.core.numbering_settings import NumberingSettings
from bonsai.tool import numbering


def test_scope_filters_objects_before_deduplicating(monkeypatch):
    model = ifcopenshell.file(schema="IFC4")
    door = ifcopenshell.api.root.create_entity(model, ifc_class="IfcDoor")
    wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall")

    def obj(name, x):
        return SimpleNamespace(name_full=name, matrix_world=Matrix.Translation((x, 0, 0)), bound_box=None)

    first, selected, excluded = obj("A", 0), obj("B", 2), obj("C", 4)
    entities = {id(first): door, id(selected): door, id(excluded): wall}
    monkeypatch.setattr(numbering.tool.Ifc, "get", lambda: model)
    monkeypatch.setattr(numbering.tool.Ifc, "get_entity", lambda obj: entities.get(id(obj)))
    monkeypatch.setattr(numbering.tool.Project.Link, "is_linked_element", lambda obj: False)
    context = SimpleNamespace(scene=SimpleNamespace(objects=[first, selected, excluded]), selected_objects=[selected])
    scope = numbering.collect_scope(context, NumberingSettings(selected_types=("IfcDoor",), selected_toggle=True))
    assert [item.step_id for item in scope.items] == [door.id()]
    assert scope.items[0].position_mm == (2000, 0, 0)
    assert scope.outside_ids == ()
    assert numbering.get_class_counts(context, NumberingSettings(selected_types=(), selected_toggle=True)) == {
        "IfcDoor": 1
    }


def test_equal_height_storeys_are_ordered_by_guid():
    model = ifcopenshell.file(schema="IFC4")
    first = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey", name="Level")
    second = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey", name="Level")
    first.GlobalId, second.GlobalId = "2VvHcvJH09fxaj3Ms0tOaB", "1VvHcvJH09fxaj3Ms0tOaB"
    assert numbering.get_storey_indices(model, {first.id(): 7}) == {second.id(): 0, first.id(): 7}
    assert bpy.app.background


def test_scope_resolves_variable_queries(monkeypatch):
    import ifcopenshell.api.spatial

    from bonsai.core.numbering import NumberingOptions, NumberingVariable

    model = ifcopenshell.file(schema="IFC4")
    door = ifcopenshell.api.root.create_entity(model, ifc_class="IfcDoor", name="D")
    storey = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey", name="Level 2")
    ifcopenshell.api.spatial.assign_container(model, products=[door], relating_structure=storey)
    obj = SimpleNamespace(name_full="A", matrix_world=Matrix(), bound_box=None)
    monkeypatch.setattr(numbering.tool.Ifc, "get", lambda: model)
    monkeypatch.setattr(numbering.tool.Ifc, "get_entity", lambda _: door)
    monkeypatch.setattr(numbering.tool.Project.Link, "is_linked_element", lambda obj: False)
    context = SimpleNamespace(scene=SimpleNamespace(objects=[obj]), selected_objects=[])
    variables = (
        NumberingVariable("storey.count"),
        NumberingVariable("storey.Name"),
        NumberingVariable("substr({{class}}, 3, 4)"),
        NumberingVariable("count(storey)"),
        NumberingVariable("space.Name"),
        NumberingVariable("upper({{space.Name}})"),
        NumberingVariable("upper({{storey.Name}})"),
    )
    options = NumberingOptions(variables=variables)
    scope = numbering.collect_scope(context, NumberingSettings(options=options), storey_overrides={storey.id(): 4})
    assert dict(scope.items[0].values) == {
        ("ordinal", "storey"): numbering.OrdinalIndex(4),
        ("value", "storey.Name"): "Level 2",
        ("value", "substr({{class}}, 3, 4)"): "D",
        ("restart", "storey"): storey.id(),
        ("value", "space.Name"): None,
        ("value", "upper({{space.Name}})"): None,  # Not "NONE", so its prefix is left out.
        ("value", "upper({{storey.Name}})"): "LEVEL 2",
    }


def test_ifc_class_queries_use_the_entity_class_without_parsing(monkeypatch):
    model = ifcopenshell.file(schema="IFC4")
    wall = model.create_entity("IfcWallStandardCase")

    def unexpected_query(*args):
        raise AssertionError("The IFC class is already available on the element.")

    monkeypatch.setattr(ifcopenshell.util.selector, "get_element_value", unexpected_query)
    assert numbering._query_value(wall, "value", "class", {}) == "IfcWallStandardCase"
    assert numbering._query_value(wall, "restart", "class", {}) == "IfcWallStandardCase"
