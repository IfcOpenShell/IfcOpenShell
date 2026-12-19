# IfcPatch - IFC patching utiliy
# Copyright (C) 2020, 2021, 2022 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcPatch.
#
# IfcPatch is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcPatch is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcPatch.  If not, see <http://www.gnu.org/licenses/>.

from logging import Logger
from typing import Union

import ifcopenshell
import ifcopenshell.api.project
import ifcopenshell.guid
import ifcopenshell.util.selector

import ifcpatch


class Patcher(ifcpatch.BasePatcher):
    def __init__(
        self,
        file: ifcopenshell.file,
        logger: Union[Logger, None] = None,
        query: str = "IfcWall",
        assume_asset_uniqueness_by_name: bool = False,
    ):
        """Extract certain elements into a new model

        Extract a subset of elements from an existing IFC data set and save it
        to a new IFC file. For example, you might want to extract only the walls
        in a model and save it as a new model.

        :param query: A query to select the subset of IFC elements, using the
            ifcopenshell.util.selector.filter_elements grammar. Supports
            exclusion (blacklist) via '!' on entity classes and '!=' on
            attribute / pset / material / classification / location / group
            facets. Entity-class exclusion does not auto-seed from "all
            elements", so a bare '! IfcSlab' query returns nothing — start
            with a broad include (e.g. 'IfcProduct', 'IfcElement') and
            subtract from it.
        :param assume_asset_uniqueness_by_name: Avoid adding assets (profiles, materials, styles)
            with the same name multiple times. Which helps in avoiding duplicated assets.
            -----
            Note that it assumes different project assets use different names
            (you can run IFC Assets Validation to confirm).
            If they're not and this option is enabled, it may lead to confusing results
            (mixed up profiles, materials, styles).
            So either need to ensure assets naming is unique or disable this option.

        Example:

        .. code:: python

            # Extract all walls
            ifcpatch.execute({"input": "input.ifc", "file": model, "recipe": "ExtractElements", "arguments": ["IfcWall"]})

            # Extract all slabs
            ifcpatch.execute({"input": "input.ifc", "file": model, "recipe": "ExtractElements", "arguments": ["IfcSlab"]})

            # Extract all walls and slabs
            ifcpatch.execute({"input": "input.ifc", "file": model, "recipe": "ExtractElements", "arguments": ["IfcWall, IfcSlab"]})

            # Extract everything except slabs (seed with a broad include, then subtract)
            ifcpatch.execute({"input": "input.ifc", "file": model, "recipe": "ExtractElements", "arguments": ["IfcProduct, ! IfcSlab"]})

            # Extract walls whose Name is not "Foo"
            ifcpatch.execute({"input": "input.ifc", "file": model, "recipe": "ExtractElements", "arguments": ["IfcWall, attribute.Name != \"Foo\""]})
        """
        super().__init__(file, logger)
        self.query = query
        self.assume_asset_uniqueness_by_name = assume_asset_uniqueness_by_name

    def patch(self):
        self.contained_ins: dict[str, set[ifcopenshell.entity_instance]] = {}
        self.aggregates: dict[str, set[ifcopenshell.entity_instance]] = {}
        self.new = ifcopenshell.file(schema_version=self.file.schema_version)
        self.owner_history = None
        self.reuse_identities: dict[int, ifcopenshell.entity_instance] = {}
        for owner_history in self.file.by_type("IfcOwnerHistory"):
            self.owner_history = self.new.add(owner_history)
            break
        self.add_element(self.file.by_type("IfcProject")[0])
        for element in ifcopenshell.util.selector.filter_elements(self.file, self.query):
            self.add_element(element)
        self.create_spatial_tree()
        self.copy_relationships_between_elements()
        self.file = self.new

    def add_element(self, element: ifcopenshell.entity_instance) -> None:
        new_element = self.append_asset(element)
        if not new_element:
            return
        self.add_spatial_structures(element, new_element)
        self.add_decomposition_parents(element, new_element)

    def append_asset(self, element: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
        try:
            return self.new.by_guid(element.GlobalId)
        except:
            pass
        if element.is_a("IfcProject"):
            proj = self.new.add(element)
            for ctx in element.RepresentationContexts or ():
                for coop in getattr(ctx, "HasCoordinateOperation", ()):
                    self.new.add(coop)
            return proj
        return ifcopenshell.api.project.append_asset(
            self.new,
            library=self.file,
            element=element,
            reuse_identities=self.reuse_identities,
            assume_asset_uniqueness_by_name=self.assume_asset_uniqueness_by_name,
        )

    def add_spatial_structures(
        self, element: ifcopenshell.entity_instance, new_element: ifcopenshell.entity_instance
    ) -> None:
        """element is IfcElement"""
        for rel in getattr(element, "ContainedInStructure", []):
            spatial_element = rel.RelatingStructure
            new_spatial_element = self.append_asset(spatial_element)
            self.contained_ins.setdefault(spatial_element.GlobalId, set()).add(new_element)
            self.add_decomposition_parents(spatial_element, new_spatial_element)

    def add_decomposition_parents(
        self, element: ifcopenshell.entity_instance, new_element: ifcopenshell.entity_instance
    ) -> None:
        """element is IfcObjectDefinition"""
        for rel in element.Decomposes:
            parent = rel.RelatingObject
            new_parent = self.append_asset(parent)
            self.aggregates.setdefault(parent.GlobalId, set()).add(new_element)
            self.add_decomposition_parents(parent, new_parent)
            self.add_spatial_structures(parent, new_parent)

    def copy_relationships_between_elements(self) -> None:
        """Copy the fills and path connections whose two ends were both extracted.

        append_asset copies an element with what it depends on, including its openings, but not
        relationships to other elements: a window arrives without the opening it fills, a wall
        without its joins to other walls. Where both ends are in the new file, copy the
        relationship, keeping its GlobalId."""

        def get_new(element: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
            try:
                return self.new.by_guid(element.GlobalId)
            except RuntimeError:
                return None

        for rel in self.file.by_type("IfcRelFillsElement"):
            opening, filling = get_new(rel.RelatingOpeningElement), get_new(rel.RelatedBuildingElement)
            if opening and filling and not get_new(rel):
                self.new.createIfcRelFillsElement(
                    rel.GlobalId, self.owner_history, rel.Name, rel.Description, opening, filling
                )
        for rel in self.file.by_type("IfcRelConnectsPathElements"):
            relating, related = get_new(rel.RelatingElement), get_new(rel.RelatedElement)
            if relating and related and not get_new(rel):
                self.new.createIfcRelConnectsPathElements(
                    rel.GlobalId,
                    self.owner_history,
                    rel.Name,
                    rel.Description,
                    self.new.add(rel.ConnectionGeometry) if rel.ConnectionGeometry else None,
                    relating,
                    related,
                    rel.RelatingPriorities,
                    rel.RelatedPriorities,
                    rel.RelatedConnectionType,
                    rel.RelatingConnectionType,
                )

    def create_spatial_tree(self) -> None:
        for relating_structure_guid, related_elements in self.contained_ins.items():
            self.new.createIfcRelContainedInSpatialStructure(
                ifcopenshell.guid.new(),
                self.owner_history,
                None,
                None,
                list(related_elements),
                self.new.by_guid(relating_structure_guid),
            )
        for relating_object_guid, related_objects in self.aggregates.items():
            self.new.createIfcRelAggregates(
                ifcopenshell.guid.new(),
                self.owner_history,
                None,
                None,
                self.new.by_guid(relating_object_guid),
                list(related_objects),
            )
