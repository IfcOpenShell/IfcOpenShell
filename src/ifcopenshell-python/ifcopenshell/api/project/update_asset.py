# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.
#
# This file was generated with the assistance of an AI coding tool.

from collections.abc import Iterator
from typing import Any, Literal

import ifcopenshell
import ifcopenshell.api.classification
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.profile
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.style
import ifcopenshell.api.type
import ifcopenshell.guid
import ifcopenshell.util.element

Source = Literal["LIBRARY", "PROJECT"]

RESOURCE_CLASSES = ("IfcMaterial", "IfcProfileDef", "IfcPresentationStyle")

# Inverse references that describe a resource rather than use it. They stay
# with the resource when another resource takes over its users.
DEFINITION_CLASSES = {
    "IfcMaterial": (
        "IfcMaterialDefinitionRepresentation",
        "IfcMaterialProperties",
        "IfcExternalReferenceRelationship",
        "IfcMaterialRelationship",
    ),
    "IfcProfileDef": ("IfcProfileProperties", "IfcExternalReferenceRelationship"),
    "IfcPresentationStyle": ("IfcExternalReferenceRelationship",),
}

# Relationships of the old type that are handled separately, not moved as-is.
HANDLED_RELATIONSHIPS = (
    "IfcRelDefinesByType",
    "IfcRelAssociatesMaterial",
    "IfcRelAssociatesClassification",
    "IfcRelNests",
)

TYPE_ATTRIBUTES_TO_SKIP = ("type", "GlobalId", "OwnerHistory", "RepresentationMaps", "HasPropertySets")


def update_asset(
    file: ifcopenshell.file,
    library: ifcopenshell.file,
    element: ifcopenshell.entity_instance,
    attributes: Source = "LIBRARY",
    geometry: Source = "LIBRARY",
    materials: Source = "LIBRARY",
    profiles: Source = "LIBRARY",
    styles: Source = "LIBRARY",
    property_sets: Source = "LIBRARY",
    classifications: Source = "LIBRARY",
    keep_project_property_sets: bool = False,
    keep_project_classifications: bool = False,
) -> ifcopenshell.entity_instance:
    """Updates a type that was appended from a library with the library's current version

    The type in the project is found by the GlobalId of ``element``, and must
    be of the same class. Each part of the type can come from the library or
    stay as it is in the project:

    - ``attributes``: Name, Description, PredefinedType and the type's other
      direct attributes.
    - ``geometry``: the type's representation maps.
    - ``materials``: the type's material assignment. If the library's is used,
      materials in the project with the same name as the library's are
      replaced by the library's definitions everywhere they are used.
    - ``profiles`` and ``styles``: if the library's are used, profiles and
      presentation styles of the updated type with the same name as the
      library's are replaced by the library's definitions everywhere they are
      used. Otherwise the project's same-named ones are kept.
    - ``property_sets`` and ``classifications``: the type's property sets and
      classification references. ``keep_project_property_sets`` and
      ``keep_project_classifications`` also keep the project's ones that the
      library's version doesn't have.

    The type keeps its GlobalId, its occurrences and every other relationship,
    such as documents, groups and project library declarations. Occurrences
    keep their material layer and profile set usage settings. Ports of
    distribution types come from the library.

    :param library: The library file containing the current version of the type.
    :param element: The IfcTypeProduct in the library.
    :return: The updated type in the project.

    Example:

    .. code:: python

        library = ifcopenshell.open("/path/to/library.ifc")
        wall_type = library.by_type("IfcWallType")[0]
        ifcopenshell.api.project.append_asset(model, library=library, element=wall_type)

        # Later, after the type was changed in the library, update the
        # project's copy but keep the project's property sets.
        library = ifcopenshell.open("/path/to/library.ifc")
        wall_type = library.by_guid(wall_type.GlobalId)
        ifcopenshell.api.project.update_asset(model, library=library, element=wall_type, property_sets="PROJECT")
    """
    usecase = Usecase()
    usecase.file = file
    usecase.library = library
    usecase.settings = {
        "attributes": attributes,
        "geometry": geometry,
        "materials": materials,
        "profiles": profiles,
        "styles": styles,
        "property_sets": property_sets,
        "classifications": classifications,
        "keep_project_property_sets": keep_project_property_sets,
        "keep_project_classifications": keep_project_classifications,
    }
    return usecase.execute(element)


class Usecase:
    file: ifcopenshell.file
    library: ifcopenshell.file
    settings: dict[str, Any]

    def execute(self, element: ifcopenshell.entity_instance) -> ifcopenshell.entity_instance:
        if not element.is_a("IfcTypeProduct"):
            raise ValueError(f"Only types can be updated from a library, not {element.is_a()}.")
        try:
            old = self.file.by_guid(element.GlobalId)
        except RuntimeError:
            raise ValueError(f"The project has no element with GlobalId {element.GlobalId} to update.")
        if old.is_a() != element.is_a():
            raise ValueError(f"The project's {old.is_a()} can't be updated from a library {element.is_a()}.")
        global_id = old.GlobalId

        # Move project GlobalIds that also exist in the library out of the way,
        # so that append_asset adds the library's version as a new type instead
        # of reusing the old one, its property sets or its relationships.
        library_global_ids = {e.GlobalId for e in self.library.by_type("IfcRoot")}
        self.moved_global_ids: dict[int, str] = {}
        for root in self.file.by_type("IfcRoot"):
            if root.GlobalId in library_global_ids:
                self.moved_global_ids[root.id()] = root.GlobalId
                root.GlobalId = ifcopenshell.guid.new()

        self.existing_resources = {c: set(self.file.by_type(c)) for c in RESOURCE_CLASSES}
        old_material = ifcopenshell.util.element.get_material(old, should_skip_usage=True)
        new = ifcopenshell.api.project.append_asset(self.file, library=self.library, element=element)

        if self.settings["attributes"] == "PROJECT":
            self.copy_attributes(old, new)
        if self.settings["geometry"] == "PROJECT":
            self.move_representation_maps(old, new)
        if self.settings["materials"] == "PROJECT":
            self.move_material(old, new)
        self.update_property_sets(old, new)
        self.update_classifications(old, new)

        self.move_occurrences(old, new)
        for inverse in self.file.get_inverse(old):
            if not inverse.is_a() in HANDLED_RELATIONSHIPS:
                ifcopenshell.util.element.replace_attribute(inverse, old, new)

        for ifc_class in RESOURCE_CLASSES:
            if self.settings[self.get_setting_name(ifc_class)] == "LIBRARY":
                self.use_library_definitions(new, ifc_class)
        for ifc_class in RESOURCE_CLASSES:
            if self.settings[self.get_setting_name(ifc_class)] == "PROJECT":
                self.use_project_definitions(ifc_class)

        ifcopenshell.api.root.remove_product(self.file, product=old)
        if old_material and old_material.is_a() != "IfcMaterial" and not self.file.get_total_inverses(old_material):
            ifcopenshell.api.material.remove_material_set(self.file, material=old_material)
        self.remove_unused_added_resources()
        self.restore_global_ids(new, global_id)
        return new

    def get_setting_name(self, ifc_class: str) -> str:
        return {"IfcMaterial": "materials", "IfcProfileDef": "profiles", "IfcPresentationStyle": "styles"}[ifc_class]

    def copy_attributes(self, old: ifcopenshell.entity_instance, new: ifcopenshell.entity_instance) -> None:
        for name, value in old.get_info(include_identifier=False, recursive=False).items():
            if name in TYPE_ATTRIBUTES_TO_SKIP or isinstance(value, ifcopenshell.entity_instance):
                continue
            setattr(new, name, value)

    def move_representation_maps(self, old: ifcopenshell.entity_instance, new: ifcopenshell.entity_instance) -> None:
        for representation_map in list(new.RepresentationMaps or []):
            representation = representation_map.MappedRepresentation
            ifcopenshell.api.geometry.unassign_representation(self.file, product=new, representation=representation)
            ifcopenshell.api.geometry.remove_representation(self.file, representation=representation)
        new.RepresentationMaps = old.RepresentationMaps
        old.RepresentationMaps = None

    def move_material(self, old: ifcopenshell.entity_instance, new: ifcopenshell.entity_instance) -> None:
        library_material = ifcopenshell.util.element.get_material(new, should_skip_usage=True)
        if library_material:
            ifcopenshell.api.material.unassign_material(self.file, products=[new])
            if library_material.is_a() != "IfcMaterial" and not self.file.get_total_inverses(library_material):
                ifcopenshell.api.material.remove_material_set(self.file, material=library_material)
        if material := ifcopenshell.util.element.get_material(old, should_skip_usage=True):
            ifcopenshell.api.material.assign_material(self.file, products=[new], material=material)

    def update_property_sets(self, old: ifcopenshell.entity_instance, new: ifcopenshell.entity_instance) -> None:
        old_psets = list(old.HasPropertySets or [])
        if self.settings["property_sets"] == "PROJECT":
            for pset in list(new.HasPropertySets or []):
                ifcopenshell.api.pset.remove_pset(self.file, product=new, pset=pset)
            kept = old_psets
        elif self.settings["keep_project_property_sets"]:
            library_names = {p.Name for p in new.HasPropertySets or []}
            kept = [p for p in old_psets if p.Name not in library_names]
        else:
            return
        if kept:
            new.HasPropertySets = list(new.HasPropertySets or []) + kept
            old.HasPropertySets = [p for p in old_psets if p not in kept] or None

    def update_classifications(self, old: ifcopenshell.entity_instance, new: ifcopenshell.entity_instance) -> None:
        if self.settings["classifications"] == "PROJECT":
            for rel in self.get_classification_rels(new):
                reference = rel.RelatingClassification
                ifcopenshell.api.classification.remove_reference(self.file, reference=reference, products=[new])
            moved = self.get_classification_rels(old)
        elif self.settings["keep_project_classifications"]:
            library_keys = {self.get_classification_key(r) for r in self.get_classification_rels(new)}
            moved = [r for r in self.get_classification_rels(old) if self.get_classification_key(r) not in library_keys]
        else:
            return
        for rel in moved:
            ifcopenshell.util.element.replace_attribute(rel, old, new)

    def get_classification_rels(self, element: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
        return [r for r in element.HasAssociations if r.is_a("IfcRelAssociatesClassification")]

    def get_classification_key(self, rel: ifcopenshell.entity_instance) -> tuple:
        reference = rel.RelatingClassification
        identification = getattr(reference, "Identification", None) or getattr(reference, "ItemReference", None)
        return (reference.is_a(), identification, reference.Name)

    def move_occurrences(self, old: ifcopenshell.entity_instance, new: ifcopenshell.entity_instance) -> None:
        occurrences = list(ifcopenshell.util.element.get_types(old))
        if not occurrences:
            return
        usages = {o: self.get_usage_attributes(o) for o in occurrences}
        # Like append_asset, don't run listeners here: an application such as Bonsai
        # can only react to the new type once it has finished setting it up.
        ifcopenshell.api.type.assign_type(
            self.file,
            should_run_listeners=False,  # ty:ignore[unknown-argument]
            related_objects=occurrences,
            relating_type=new,
        )
        for occurrence, usage_attributes in usages.items():
            if usage_attributes:
                self.restore_usage_attributes(occurrence, usage_attributes)

    def get_usage_attributes(self, element: ifcopenshell.entity_instance) -> dict[str, Any] | None:
        if (material := ifcopenshell.util.element.get_material(element)) and material.is_a().endswith("SetUsage"):
            return material.get_info()

    def restore_usage_attributes(self, element: ifcopenshell.entity_instance, usage_attributes: dict[str, Any]) -> None:
        material = ifcopenshell.util.element.get_material(element)
        if not material or material.is_a() != usage_attributes["type"]:
            return
        if material.is_a("IfcMaterialLayerSetUsage"):
            names = ("LayerSetDirection", "DirectionSense", "OffsetFromReferenceLine", "ReferenceExtent")
        else:
            names = ("CardinalPoint", "ReferenceExtent")
        for name in names:
            if name in usage_attributes:
                setattr(material, name, usage_attributes[name])

    def use_library_definitions(self, new: ifcopenshell.entity_instance, ifc_class: str) -> None:
        """Replace project resources of the updated type with the library's same-named ones, everywhere."""
        for resource in list(self.get_used_resources(new, ifc_class)):
            if resource not in self.existing_resources[ifc_class] or not (name := self.get_name(resource)):
                continue  # Already added from the library, or can't be matched.
            library_resource = next(
                (
                    e
                    for e in self.library.by_type(ifc_class)
                    if self.is_same_kind(e, resource) and self.get_name(e) == name
                ),
                None,
            )
            if library_resource is None:
                continue
            replacement = ifcopenshell.api.project.append_asset(
                self.file, library=self.library, element=library_resource, assume_asset_uniqueness_by_name=False
            )
            self.merge(resource, replacement, ifc_class)
            self.existing_resources[ifc_class].discard(resource)

    def use_project_definitions(self, ifc_class: str) -> None:
        """Replace resources added during the update with the project's same-named ones, everywhere."""
        for resource in set(self.file.by_type(ifc_class)) - self.existing_resources[ifc_class]:
            if not (name := self.get_name(resource)):
                continue
            existing = next(
                (
                    e
                    for e in self.existing_resources[ifc_class]
                    if self.is_same_kind(e, resource) and self.get_name(e) == name
                ),
                None,
            )
            if existing is not None:
                self.merge(resource, existing, ifc_class)

    def get_used_resources(
        self, element: ifcopenshell.entity_instance, ifc_class: str
    ) -> Iterator[ifcopenshell.entity_instance]:
        materials = ifcopenshell.util.element.get_materials(element)
        if ifc_class == "IfcMaterial":
            yield from materials
            return
        traversed = set()
        for representation_map in element.RepresentationMaps or []:
            traversed.update(self.file.traverse(representation_map))
        material = ifcopenshell.util.element.get_material(element, should_skip_usage=True)
        if material:
            traversed.update(self.file.traverse(material))
        if ifc_class == "IfcProfileDef":
            yield from {e for e in traversed if e.is_a("IfcProfileDef")}
            return
        styled_items = {s for e in traversed if e.is_a("IfcRepresentationItem") for s in e.StyledByItem}
        for material in materials:
            for definition in material.HasRepresentation:
                for representation in definition.Representations:
                    styled_items.update(i for i in representation.Items if i.is_a("IfcStyledItem"))
        styles = set()
        for styled_item in styled_items:
            for style in styled_item.Styles:
                if style.is_a("IfcPresentationStyleAssignment"):
                    styles.update(style.Styles)
                else:
                    styles.add(style)
        yield from {s for s in styles if s.is_a("IfcPresentationStyle")}

    def get_name(self, resource: ifcopenshell.entity_instance) -> str | None:
        return resource.ProfileName if resource.is_a("IfcProfileDef") else resource.Name

    def is_same_kind(self, a: ifcopenshell.entity_instance, b: ifcopenshell.entity_instance) -> bool:
        if a.is_a("IfcProfileDef"):
            return b.is_a("IfcProfileDef")
        return a.is_a() == b.is_a()

    def merge(
        self, loser: ifcopenshell.entity_instance, survivor: ifcopenshell.entity_instance, ifc_class: str
    ) -> None:
        """Point every user of ``loser`` at ``survivor``, then remove ``loser``."""
        for inverse in self.file.get_inverse(loser):
            if not inverse.is_a() in DEFINITION_CLASSES[ifc_class]:
                ifcopenshell.util.element.replace_attribute(inverse, loser, survivor)
        self.remove_resource(loser, ifc_class)

    def remove_resource(self, resource: ifcopenshell.entity_instance, ifc_class: str) -> None:
        if ifc_class == "IfcMaterial":
            ifcopenshell.api.material.remove_material(self.file, material=resource)
        elif ifc_class == "IfcProfileDef":
            ifcopenshell.api.profile.remove_profile(self.file, profile=resource)
        else:
            ifcopenshell.api.style.remove_style(self.file, style=resource)

    def is_used(self, resource: ifcopenshell.entity_instance, ifc_class: str) -> bool:
        return any(not i.is_a() in DEFINITION_CLASSES[ifc_class] for i in self.file.get_inverse(resource))

    def remove_unused_added_resources(self) -> None:
        # Materials first: removing one frees the styles of its representation.
        for ifc_class in RESOURCE_CLASSES:
            for resource in set(self.file.by_type(ifc_class)) - self.existing_resources[ifc_class]:
                if not self.is_used(resource, ifc_class):
                    self.remove_resource(resource, ifc_class)

    def restore_global_ids(self, new: ifcopenshell.entity_instance, global_id: str) -> None:
        new.GlobalId = global_id
        for step_id, original in self.moved_global_ids.items():
            try:
                root = self.file.by_id(step_id)
            except RuntimeError:
                continue  # Removed during the update.
            if root == new or not root.is_a("IfcRoot") or root.GlobalId == original:
                continue
            try:
                self.file.by_guid(original)
            except RuntimeError:
                root.GlobalId = original
