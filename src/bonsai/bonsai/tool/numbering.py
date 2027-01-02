# This file was generated with the assistance of an AI coding tool.
"""Read eligible IFC occurrences and their geometry from the active scene."""

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace

import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.selector
import ifcopenshell.util.unit
from mathutils import Vector

import bonsai.tool as tool
from bonsai.core.numbering import NumberingItem, OrdinalIndex
from bonsai.core.numbering_settings import NumberingSettings


@dataclass(frozen=True)
class NumberingScope:
    items: tuple[NumberingItem, ...]
    outside_ids: tuple[int, ...]
    ifc_file: object


def _is_structural(entity) -> bool:
    if not entity.is_a("IfcElement"):
        return False
    psets = ifcopenshell.util.element.get_psets(entity, psets_only=True)
    bearing = [pset.get("LoadBearing") for pset in psets.values()]
    if any(value is True for value in bearing):
        return True
    if any(value is False for value in bearing):
        return False
    return entity.is_a("IfcPile") or entity.is_a("IfcFooting") or entity.is_a("IfcDeepFoundation")


def collect_duplicate_ids(ifc_file, settings: NumberingSettings) -> tuple[int, ...]:
    try:
        schema = ifcopenshell.schema_by_name(ifc_file.schema_identifier)
        for name in set(settings.selected_types) - {"All"}:
            if schema.declaration_by_name(name).as_entity() is None:
                raise ValueError(f"{name} is not an IFC class.")
        candidates = ifc_file.by_type(settings.parent_type)
    except RuntimeError as error:
        raise ValueError(f"Unknown IFC class: {error}") from error
    classes = set(settings.selected_types)
    return tuple(
        entity.id()
        for entity in candidates
        if ("All" in classes or entity.is_a() in classes) and (not settings.structural_only or _is_structural(entity))
    )


def get_storey_indices(ifc_file, overrides: Mapping[int, int]) -> dict[int, int]:
    scale = ifcopenshell.util.unit.calculate_unit_scale(ifc_file)
    layers = sorted(
        ifc_file.by_type("IfcBuildingStorey"),
        key=lambda layer: (
            scale * ifcopenshell.util.placement.get_storey_elevation(layer),
            layer.GlobalId or "",
            layer.id(),
        ),
    )
    return {layer.id(): overrides.get(layer.id(), index) for index, layer in enumerate(layers)}


def _geometry(obj, location_type):
    bbox = obj.bound_box
    if bbox is None or all(tuple(corner) == (-1.0, -1.0, -1.0) for corner in bbox):
        return tuple(v * 1000 for v in obj.matrix_world.translation), (0, 0, 0)
    points = [obj.matrix_world @ Vector(corner) for corner in bbox]
    lower = tuple(min(point[i] for point in points) for i in range(3))
    upper = tuple(max(point[i] for point in points) for i in range(3))
    position = lower if location_type == "BOUNDING_BOX" else tuple((a + b) / 2 for a, b in zip(lower, upper))
    return tuple(p * 1000 for p in position), tuple((b - a) * 1000 for a, b in zip(lower, upper))


def _collect_objects(context, settings: NumberingSettings, eligible, selected_names=None):
    if settings.selected_toggle and selected_names is None:
        selected_names = {obj.name_full for obj in context.selected_objects}
    included = {}
    seen = set()
    for obj in sorted(context.scene.objects, key=lambda value: value.name_full):
        if tool.Project.Link.is_linked_element(obj):
            continue
        entity = tool.Ifc.get_entity(obj)
        if entity is None or entity.id() not in eligible:
            continue
        seen.add(entity.id())
        if settings.selected_toggle and obj.name_full not in selected_names:
            continue
        if settings.visible_toggle and not obj.visible_get(view_layer=context.view_layer):
            continue
        included.setdefault(entity.id(), (entity, obj))
    return included, seen


def get_class_counts(context, settings: NumberingSettings, *, selected_names=None) -> dict[str, int]:
    ifc_file = tool.Ifc.get()
    if not ifc_file:
        return {}
    eligible = set(collect_duplicate_ids(ifc_file, replace(settings, selected_types=("All",))))
    included, _ = _collect_objects(context, settings, eligible, selected_names)
    return dict(Counter(entity.is_a() for entity, _ in included.values()))


def get_scope_entities(context, settings: NumberingSettings, *, selected_names=None) -> tuple:
    ifc_file = tool.Ifc.get()
    if ifc_file is None:
        return ()
    eligible = set(collect_duplicate_ids(ifc_file, settings))
    included, _ = _collect_objects(context, settings, eligible, selected_names)
    return tuple(entity for entity, _ in included.values())


def get_value_format_types(entities, query: str) -> set[str]:
    formats = set()
    for entity in entities:
        value = _query_value(entity, "value", query, {})
        if isinstance(value, str) and value:
            formats.add("text")
        elif isinstance(value, float):
            formats.add("decimal")
        if len(formats) == 2:
            break
    return formats


def collect_scope(
    context, settings: NumberingSettings, *, storey_overrides: Mapping[int, int] | None = None, selected_names=None
) -> NumberingScope:
    ifc_file = tool.Ifc.get()
    if not ifc_file:
        raise ValueError("Open an IFC project first.")
    eligible = set(collect_duplicate_ids(ifc_file, settings))
    included, seen = _collect_objects(context, settings, eligible, selected_names)
    queries = settings.options.required_queries()
    storeys = get_storey_indices(ifc_file, storey_overrides or {}) if ("ordinal", "storey") in queries else {}
    items = []
    for step_id, (entity, obj) in included.items():
        position, dimensions = _geometry(obj, settings.location_type)
        values = tuple(((kind, query), _query_value(entity, kind, query, storeys)) for kind, query in queries)
        items.append(
            NumberingItem(step_id, getattr(entity, "GlobalId", None), entity.is_a(), position, dimensions, values)
        )
    return NumberingScope(tuple(items), tuple(sorted(seen - included.keys())), ifc_file)


def _key(value):
    """A hashable grouping key for a selector result; elements group by identity."""
    if isinstance(value, ifcopenshell.entity_instance):
        return value.id()
    if isinstance(value, (list, tuple, set)):
        return tuple(_key(v) for v in value) or None
    return None if value in (None, "") else value


def _display(value) -> str | None:
    if isinstance(value, ifcopenshell.entity_instance):
        return getattr(value, "Name", None) or value.is_a()
    if isinstance(value, (list, tuple, set)):
        return ", ".join(text for v in value if (text := _display(v))) or None
    return None if value is None else str(value)


def _variable(entity, query):
    """A {{query}} value as the format language reads it, which treats errors as missing."""
    try:
        return ifcopenshell.util.selector.get_element_value(entity, query)
    except Exception:
        return None


def _query_value(entity, kind, query, storeys):
    if query == "class":
        return entity.is_a()
    if kind == "ordinal" and query == "storey":
        storey = (
            entity
            if entity.is_a("IfcBuildingStorey")
            else ifcopenshell.util.element.get_container(entity, ifc_class="IfcBuildingStorey")
        )
        index = storeys.get(storey.id()) if storey else None
        return None if index is None else OrdinalIndex(index)
    try:
        if kind == "value" and ("{{" in query or "(" in query):
            # The format functions turn a missing value into "NONE" or "0"; treat it as empty instead,
            # so the row's prefix and suffix are left out.
            inner = re.findall(r"\{\{(.*?)\}\}", query)
            if inner and all(_display(_variable(entity, q.strip())) in ("", None) for q in inner):
                return None
            return ifcopenshell.util.selector.format(query, entity) or None
        value = ifcopenshell.util.selector.get_element_value(entity, query)
    except Exception as error:  # Lark and attribute errors from user-entered selector syntax.
        raise ValueError(f"Invalid selector syntax '{query}': {str(error).splitlines()[0]}") from error
    if kind != "value":
        return _key(value)
    return value if isinstance(value, (int, float)) else _display(value)
