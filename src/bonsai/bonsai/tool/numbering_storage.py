# This file was generated with the assistance of an AI coding tool.
"""Validate and apply numbering changes to the caller's IFC transaction."""

import re
from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.api.pset
import ifcopenshell.util.element as element_util
import ifcopenshell.util.pset as pset_util

TEXT_TYPES = {"IfcIdentifier", "IfcLabel", "IfcText"}
PRESET_PSET = "Pset_NumberingSettings"
STOREY_PSET = "Pset_Numbering"
STOREY_PROPERTY = "CustomStoreyNumber"


@dataclass(frozen=True)
class NumberingTarget:
    attribute: str = "Tag"
    pset_name: str | None = None
    property_name: str = "Number"
    custom_pset: bool = True


@dataclass(frozen=True)
class Change:
    step_id: int
    field: str
    pset_name: str | None
    value: str | None
    text_type: str
    clear: bool
    previous: str | None
    resulting: str | None


@dataclass(frozen=True)
class ChangeSet:
    changes: tuple[Change, ...]
    warnings: tuple[str, ...]
    skipped: int

    @property
    def cleared(self) -> int:
        return sum(change.clear for change in self.changes)

    @property
    def assigned(self) -> int:
        return len(self.changes) - self.cleared


@dataclass(frozen=True)
class StoreyOverrides:
    values: dict[int, int]
    invalid_ids: tuple[int, ...]


def _pset(model, entity, name, inherit=False):
    data = element_util.get_pset(entity, name, should_inherit=inherit)
    if data:
        return model.by_id(data["id"])
    return None


def _property(pset, name):
    if pset is None:
        return None
    if not pset.is_a("IfcPropertySet"):
        raise ValueError(f"{pset.Name} is not an IFC property set.")
    return next((prop for prop in pset.HasProperties if prop.Name == name), None)


def _inherited_pset(model, entity, name):
    kind = element_util.get_type(entity)
    return _pset(model, kind, name) if kind and kind != entity else None


def _validate_text(value, text_type):
    if value is not None and (not value.strip() or (text_type != "IfcText" and len(value) > 255)):
        raise ValueError("The number is empty or exceeds the IFC text limit.")


RESERVED_ATTRIBUTES = {"GlobalId", "ObjectType", "ElementType", "ProcessType"}


def _reserved(name: str) -> bool:
    # UserDefined* attributes only qualify a USERDEFINED enumeration value.
    return name in RESERVED_ATTRIBUTES or name.startswith("UserDefined")


def writable_text_attributes(schema_identifier: str, ifc_class: str) -> dict[str, str]:
    """Attribute name -> text type for the attributes of a class that can store a number."""
    declaration = ifcopenshell.schema_by_name(schema_identifier).declaration_by_name(ifc_class).as_entity()
    result = {}
    for attribute, derived in zip(declaration.all_attributes(), declaration.derived()):
        named = attribute.type_of_attribute().as_named_type()
        text_type = named.declared_type().name() if named else ""
        if not derived and text_type in TEXT_TYPES and not _reserved(attribute.name()):
            result[attribute.name()] = text_type
    return result


def _attribute_change(model, entity, target, number):
    name = target.attribute
    declaration = ifcopenshell.schema_by_name(model.schema_identifier).declaration_by_name(entity.is_a()).as_entity()
    attributes = {
        attr.name(): (attr, derived) for attr, derived in zip(declaration.all_attributes(), declaration.derived())
    }
    if name not in attributes or _reserved(name):
        raise ValueError(f"#{entity.id()} ({entity.is_a()}) cannot store a number in {name}.")
    attribute, derived = attributes[name]
    attr_type = attribute.type_of_attribute().as_named_type()
    text_type = attr_type.declared_type().name() if attr_type else ""
    if derived or text_type not in TEXT_TYPES:
        raise ValueError(f"#{entity.id()}.{name} is not a writable IFC text attribute.")
    old = getattr(entity, name)
    if number is None and old in (None, ""):
        return None, old, None
    value = entity.is_a().removeprefix("Ifc") if number is None and name == "Name" else number
    if value is None and not attribute.optional():
        raise ValueError(f"#{entity.id()}.{name} is required and cannot be cleared.")
    _validate_text(value, text_type)
    change = Change(entity.id(), name, None, value, text_type, number is None, old, value) if value != old else None
    return change, value, None


def _resolve_pset(model, entity, target):
    name = target.pset_name
    if (
        not name
        or not name.strip()
        or len(name) > 255
        or not target.property_name.strip()
        or len(target.property_name) > 255
        or target.property_name == "id"
    ):
        raise ValueError("Specify a valid property set and property name.")
    if not entity.is_a("IfcObject"):
        raise ValueError(f"#{entity.id()} ({entity.is_a()}) cannot store an occurrence property set.")
    templates = pset_util.get_template(model.schema_identifier)
    if name == "Common" or not target.custom_pset or templates.get_by_name(name):
        applicable = templates.get_applicable_names(entity.is_a(), pset_only=True)
        if name == "Common":
            stem = f"Pset_{entity.is_a().removeprefix('Ifc')}"
            preferred = (f"{stem}Common", f"{stem}TypeCommon")
            candidates = [*preferred, *sorted(value for value in applicable if "Common" in value)]
            name = next((candidate for candidate in candidates if candidate in applicable), "")
        if not name or name not in applicable:
            raise ValueError(f"No applicable {target.pset_name} property set for {entity.is_a()}.")
    return name, templates.get_by_name(name)


def _pset_change(model, entity, target, number):
    name, template = _resolve_pset(model, entity, target)
    field = target.property_name
    direct = _property(_pset(model, entity, name), field)
    inherited = _property(_inherited_pset(model, entity, name), field)
    effective = direct if direct is not None else inherited

    def nominal(prop):
        if prop is None:
            return None
        if not prop.is_a("IfcPropertySingleValue"):
            raise ValueError(f"{name}.{field} is not a single IFC value.")
        return prop.NominalValue

    old, inherited_value = nominal(effective), nominal(inherited)
    template_field = next((p for p in template.HasPropertyTemplates if p.Name == field), None) if template else None
    if template_field and (
        not template_field.is_a("IfcSimplePropertyTemplate") or template_field.TemplateType != "P_SINGLEVALUE"
    ):
        raise ValueError(f"{name}.{field} is not a single IFC value.")
    text_type = (template_field.PrimaryMeasureType if template_field else None) or (old.is_a() if old else "IfcLabel")
    if text_type not in TEXT_TYPES or (old is not None and not old.is_a() in TEXT_TYPES):
        raise ValueError(f"{name}.{field} is not an IFC text property.")
    _validate_text(number, text_type)
    old_text = old.wrappedValue if old else None
    inherited_text = inherited_value.wrappedValue if inherited_value else None
    if number is None:
        if direct is None:
            return None, inherited_text, None
        warning = f"#{entity.id()} inherits {name}.{field} after clearing." if inherited_text is not None else None
        return (
            Change(entity.id(), field, name, None, text_type, True, old_text, inherited_text),
            inherited_text,
            warning,
        )
    if direct is not None and number == old_text:
        return None, old_text, None
    return Change(entity.id(), field, name, number, text_type, False, old_text, number), number, None


def prepare_changes(
    ifc_file,
    assignments: Sequence[tuple[int, str]],
    clear_ids: Collection[int],
    target: NumberingTarget,
    *,
    duplicate_ids: Collection[int] = (),
) -> ChangeSet:
    requested = dict(assignments)
    requested.update((step_id, None) for step_id in clear_ids if step_id not in requested)
    changes = []
    warnings = []
    values = {}
    resolve = _pset_change if target.pset_name is not None else _attribute_change
    for step_id, number in requested.items():
        change, values[step_id], warning = resolve(ifc_file, ifc_file.by_id(step_id), target, number)
        if change is not None:
            changes.append(change)
        if warning:
            warnings.append(warning)
    duplicates = defaultdict(list)
    for step_id in sorted(set(duplicate_ids)):
        if step_id not in values:
            try:
                # Resolve the current effective value without applying a hypothetical clear.
                entity = ifc_file.by_id(step_id)
                if target.pset_name is not None:
                    name, _ = _resolve_pset(ifc_file, entity, target)
                    pset = element_util.get_pset(entity, name) or {}
                    values[step_id] = pset.get(target.property_name)
                else:
                    values[step_id] = getattr(entity, target.attribute, None)
            except ValueError:
                continue
        value = values[step_id]
        if isinstance(value, str) and value.strip():
            duplicates[value].append(step_id)
    warnings.extend(
        f"Duplicate number {value!r} on IFC IDs {ids}." for value, ids in duplicates.items() if len(ids) > 1
    )
    return ChangeSet(tuple(changes), tuple(warnings), len(requested) - len(changes))


def _write_property(model, entity, name, field, value, text_type):
    pset = _pset(model, entity, name)
    if value is None and _property(pset, field) is None:
        return
    if pset is None:
        pset = ifcopenshell.api.pset.add_pset(model, product=entity, name=name)
    elif element_util.get_elements_by_pset(pset) - {entity}:
        (pset,) = ifcopenshell.api.pset.unshare_pset(model, products=[entity], pset=pset)
    wrapped = model.create_entity(text_type, value) if value is not None else None
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={field: wrapped})
    if not pset.HasProperties:
        ifcopenshell.api.pset.remove_pset(model, product=entity, pset=pset)


def apply_changes(ifc_file, changes: ChangeSet) -> None:
    for change in changes.changes:
        entity = ifc_file.by_id(change.step_id)
        if change.pset_name is None:
            setattr(entity, change.field, change.value)
            if entity.is_a("IfcRoot"):
                ifcopenshell.api.owner.update_owner_history(ifc_file, element=entity)
        else:
            _write_property(ifc_file, entity, change.pset_name, change.field, change.value, change.text_type)


def _project(model):
    projects = model.by_type("IfcProject")
    if len(projects) != 1:
        raise ValueError("Numbering presets require exactly one IFC project.")
    return projects[0]


def read_presets(ifc_file) -> dict[str, str]:
    data = element_util.get_pset(_project(ifc_file), PRESET_PSET, should_inherit=False) or {}
    return {key: value for key, value in data.items() if key != "id" and isinstance(value, str)}


def validate_preset_name(name: str) -> None:
    if not name.strip() or name.casefold() == "id" or len(name) > 255:
        raise ValueError("Choose a nonempty, non-reserved preset name.")


def write_preset(ifc_file, name: str, payload: str | None) -> None:
    validate_preset_name(name)
    _write_property(ifc_file, _project(ifc_file), PRESET_PSET, name, payload, "IfcText")


def clear_presets(ifc_file) -> None:
    project = _project(ifc_file)
    if pset := _pset(ifc_file, project, PRESET_PSET):
        if element_util.get_elements_by_pset(pset) - {project}:
            ifcopenshell.api.pset.unassign_pset(ifc_file, products=[project], pset=pset)
        else:
            ifcopenshell.api.pset.remove_pset(ifc_file, product=project, pset=pset)


def read_storey_overrides(ifc_file) -> StoreyOverrides:
    values, invalid = {}, []
    for storey in ifc_file.by_type("IfcBuildingStorey"):
        data = element_util.get_pset(storey, STOREY_PSET, should_inherit=False) or {}
        value = data.get(STOREY_PROPERTY)
        if value is None:
            continue
        if isinstance(value, (str, int)) and re.fullmatch(r"[+-]?\d+", str(value).strip()):
            values[storey.id()] = int(value)
        else:
            invalid.append(storey.id())
    return StoreyOverrides(values, tuple(invalid))


def write_storey_override(ifc_file, storey_id: int, number: int | None) -> None:
    storey = ifc_file.by_id(storey_id)
    if not storey.is_a("IfcBuildingStorey"):
        raise ValueError("Select an IFC building storey.")
    value = str(number) if number is not None else None
    _write_property(ifc_file, storey, STOREY_PSET, STOREY_PROPERTY, value, "IfcLabel")
