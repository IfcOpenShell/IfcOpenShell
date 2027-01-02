# This file was generated with the assistance of an AI coding tool.
import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.util.element
import pytest

from bonsai.tool import numbering_storage as storage


def wall(model):
    return ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall")


def test_attribute_preflight_checks_every_target_before_writing():
    model = ifcopenshell.file(schema="IFC4")
    first = wall(model)
    second = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey")
    with pytest.raises(ValueError, match="Tag"):
        storage.prepare_changes(model, [(first.id(), "01"), (second.id(), "02")], (), storage.NumberingTarget())
    assert first.Tag is None


def test_inherited_pset_override_leaves_type_and_sibling_unchanged():
    model = ifcopenshell.file(schema="IFC4")
    first, second = wall(model), wall(model)
    kind = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWallType")
    ifcopenshell.api.type.assign_type(model, related_objects=[first, second], relating_type=kind)
    pset = ifcopenshell.api.pset.add_pset(model, product=kind, name="Pset_Numbering")
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"Number": "original"})
    target = storage.NumberingTarget(pset_name="Pset_Numbering")
    storage.apply_changes(model, storage.prepare_changes(model, [(first.id(), "01")], (), target))
    get_pset = ifcopenshell.util.element.get_pset
    assert get_pset(first, "Pset_Numbering", "Number") == "01"
    assert get_pset(second, "Pset_Numbering", "Number") == "original"
    storage.apply_changes(model, storage.prepare_changes(model, (), [first.id()], target))
    assert get_pset(first, "Pset_Numbering", should_inherit=False) is None
    assert get_pset(first, "Pset_Numbering", "Number") == "original"


def test_unsharing_direct_pset_preserves_other_occurrences_and_properties():
    model = ifcopenshell.file(schema="IFC4")
    first, second = wall(model), wall(model)
    pset = ifcopenshell.api.pset.add_pset(model, product=first, name="Pset_Numbering")
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"Number": "old", "Other": "keep"})
    ifcopenshell.api.pset.assign_pset(model, [second], pset)
    target = storage.NumberingTarget(pset_name="Pset_Numbering")
    storage.apply_changes(model, storage.prepare_changes(model, [(first.id(), "01")], (), target))
    get_pset = ifcopenshell.util.element.get_pset
    assert get_pset(first, "Pset_Numbering", "Number") == "01"
    assert get_pset(first, "Pset_Numbering", "Other") == "keep"
    assert get_pset(second, "Pset_Numbering", "Number") == "old"


def test_preset_and_storey_round_trip():
    model = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
    storey = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey")
    storage.write_preset(model, "doors", '{"variables":[{"syntax":"count","prefix":"D-"}]}')
    assert storage.read_presets(model) == {"doors": '{"variables":[{"syntax":"count","prefix":"D-"}]}'}
    storage.write_storey_override(model, storey.id(), 7)
    assert storage.read_storey_overrides(model).values == {storey.id(): 7}
    storage.write_storey_override(model, storey.id(), None)
    assert storage.read_storey_overrides(model).values == {}
    storage.write_preset(model, "doors", None)
    assert storage.read_presets(model) == {}


def test_optional_axis_tag_can_be_assigned_and_cleared():
    model = ifcopenshell.file(schema="IFC4")
    points = [model.create_entity("IfcCartesianPoint", Coordinates=point) for point in [(0.0, 0.0), (1.0, 0.0)]]
    curve = model.create_entity("IfcPolyline", Points=points)
    axis = model.create_entity("IfcGridAxis", AxisTag="A", AxisCurve=curve, SameSense=True)
    target = storage.NumberingTarget(attribute="AxisTag")
    storage.apply_changes(model, storage.prepare_changes(model, [(axis.id(), "B")], (), target))
    assert axis.AxisTag == "B"
    storage.apply_changes(model, storage.prepare_changes(model, (), [axis.id()], target))
    assert axis.AxisTag is None


def test_schema_required_other_text_attribute_cannot_be_cleared():
    model = ifcopenshell.file(schema="IFC4")
    organization = model.create_entity("IfcOrganization", Name="Test")
    application = model.create_entity(
        "IfcApplication",
        ApplicationDeveloper=organization,
        Version="1",
        ApplicationFullName="Test",
        ApplicationIdentifier="TEST",
    )
    with pytest.raises(ValueError, match="required"):
        storage.prepare_changes(model, (), [application.id()], storage.NumberingTarget(attribute="Version"))
    assert application.Version == "1"


def test_unchanged_elements_participate_in_duplicate_check():
    model = ifcopenshell.file(schema="IFC4")
    first, second = wall(model), wall(model)
    second.Tag = "D-1"
    result = storage.prepare_changes(
        model, [(first.id(), "D-1")], (), storage.NumberingTarget(), duplicate_ids=[first.id(), second.id()]
    )
    assert len(result.warnings) == 1
    assert "D-1" in result.warnings[0]
    assert second.Tag == "D-1"


def test_attribute_edit_preserves_type_fields():
    model = ifcopenshell.file(schema="IFC4")
    element = wall(model)
    element.PredefinedType = "USERDEFINED"
    element.ObjectType = None
    storage.apply_changes(model, storage.prepare_changes(model, [(element.id(), "01")], (), storage.NumberingTarget()))
    assert (element.Tag, element.PredefinedType, element.ObjectType) == ("01", "USERDEFINED", None)


def test_storey_invalid_override_does_not_replace_automatic_index():
    model = ifcopenshell.file(schema="IFC4")
    storey = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey")
    pset = ifcopenshell.api.pset.add_pset(model, product=storey, name=storage.STOREY_PSET)
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={storage.STOREY_PROPERTY: "7.5"})
    overrides = storage.read_storey_overrides(model)
    assert overrides.values == {}
    assert overrides.invalid_ids == (storey.id(),)


@pytest.mark.parametrize("pset_name", ["Pset_DoorCommon", "Qto_WallBaseQuantities", "x" * 256])
def test_custom_destination_cannot_bypass_schema_pset_rules(pset_name):
    model = ifcopenshell.file(schema="IFC4")
    element = wall(model)
    target = storage.NumberingTarget(pset_name=pset_name)
    with pytest.raises(ValueError):
        storage.prepare_changes(model, [(element.id(), "01")], (), target)
    assert not element.IsDefinedBy


def test_clearing_does_not_assign_a_name_to_an_unnamed_occurrence():
    model = ifcopenshell.file(schema="IFC4")
    element = wall(model)
    element.Name = None
    change = storage.prepare_changes(model, (), [element.id()], storage.NumberingTarget(attribute="Name"))
    assert not change.changes
    assert element.Name is None


def test_clearing_project_presets_preserves_other_owner():
    model = ifcopenshell.file(schema="IFC4")
    project = ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
    other = wall(model)
    pset = ifcopenshell.api.pset.add_pset(model, product=project, name=storage.PRESET_PSET)
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"Mine": "{}"})
    model.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[other],
        RelatingPropertyDefinition=pset,
    )
    storage.clear_presets(model)
    assert storage.read_presets(model) == {}
    assert ifcopenshell.util.element.get_pset(other, storage.PRESET_PSET, "Mine") == "{}"


def test_common_destination_prefers_legacy_type_common_set():
    model = ifcopenshell.file(schema="IFC4")
    light = ifcopenshell.api.root.create_entity(model, ifc_class="IfcLightFixture")
    target = storage.NumberingTarget(pset_name="Common")
    changes = storage.prepare_changes(model, [(light.id(), "L01")], (), target)
    assert changes.changes[0].pset_name == "Pset_LightFixtureTypeCommon"
