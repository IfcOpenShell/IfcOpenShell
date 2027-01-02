# IfcPatch - IFC patching utiliy
# Copyright (C) 2020, 2021 Dion Moult <dion@thinkmoult.com>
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

import logging
import re
import tempfile
from pathlib import Path
from typing import Union

import ifcopenshell
import ifcopenshell.ifcopenshell_wrapper as W
import ifcopenshell.util.placement
import numpy as np

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _matrix_to_axis2_placement_3d(ifc_file: ifcopenshell.file, matrix: np.ndarray) -> ifcopenshell.entity_instance:
    return ifc_file.create_entity(
        "IfcAxis2Placement3D",
        Location=ifc_file.create_entity("IfcCartesianPoint", [float(v) for v in matrix[:3, 3]]),
        Axis=ifc_file.create_entity("IfcDirection", [float(v) for v in matrix[:3, 2]]),
        RefDirection=ifc_file.create_entity("IfcDirection", [float(v) for v in matrix[:3, 0]]),
    )


def _sanitize_storey_name(name: Union[str, None]) -> str:
    if not name:
        return "Unnamed"
    cleaned = _INVALID_FILENAME_CHARS.sub("_", name).strip().rstrip(".")
    if not cleaned or cleaned in (".", ".."):
        return "Unnamed"
    return cleaned


class Patcher:
    def __init__(self, file: ifcopenshell.file, logger: logging.Logger, output_dir: Union[str, None] = None):
        """Split an IFC model into multiple models based on building storey

        The new IFC model names will be named after the storey name in the
        format of {i}-{name}.ifc, where {i} is an ascending number starting from
        0 and {name} is the name of the storey.

        :param output_dir: Specifies an output directory where the new IFC models will be saved.
        :filter_glob output_dir: *.ifc;*.ifczip;*.ifcxml

        Example:

        .. code:: python

            ifcpatch.execute({"input": "input.ifc", "file": model, "recipe": "SplitByBuildingStorey", "arguments": ["C:/.../output_files"]})
        """
        self.file = file
        self.logger = logger
        self.output_dir = output_dir

    def patch(self) -> None:
        if self.output_dir is None:
            output_dir = Path()
        else:
            output_dir = Path(self.output_dir)
            if output_dir.is_file():
                raise ValueError(f"Provided path is a file, not a directory: {output_dir}")
            output_dir.mkdir(parents=True, exist_ok=True)

        storeys = self.file.by_type("IfcBuildingStorey")
        if not storeys:
            return

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir) / "source.ifc"
            self.file.write(str(temp_path))

            for i, storey in enumerate(storeys):
                dest = output_dir / f"{i}-{_sanitize_storey_name(storey.Name)}.ifc"
                old_ifc: ifcopenshell.file = ifcopenshell.open(str(temp_path))
                old_storey = (
                    old_ifc.by_guid(storey.GlobalId) if storey.GlobalId else old_ifc.by_type("IfcBuildingStorey")[i]
                )
                new_ifc = self._extract_storey(old_ifc, old_storey)
                new_ifc.write(str(dest))

    def _extract_storey(
        self, old_ifc: ifcopenshell.file, old_storey: ifcopenshell.entity_instance
    ) -> ifcopenshell.file:
        new_ifc = ifcopenshell.file(schema_version=old_ifc.schema_version)
        schema = W.schema_by_name(old_ifc.schema_identifier)

        spatial_ancestors = self._get_spatial_ancestors(old_storey)
        spatial_descendants = self._get_spatial_descendants(old_storey)
        kept_spatial = {old_storey} | spatial_ancestors | spatial_descendants
        kept_spatial |= self._get_referenced_spatial_zones(kept_spatial)

        cache: dict[int, Union[ifcopenshell.entity_instance, None]] = {}
        kept_products: set[ifcopenshell.entity_instance] = set()
        for product in old_ifc.by_type("IfcProduct"):
            if self._should_keep_product(product, old_storey, kept_spatial, spatial_ancestors, cache):
                kept_products.add(product)

        # Keep any IfcGrid whose axes are referenced by a kept product's IfcGridPlacement (IfcGridAxis.WR2).
        kept_products |= self._get_referenced_grids(kept_products)

        # Rebase kept products whose IfcLocalPlacement chain passes through an excluded product
        # (IFC2X3 requires IfcLocalPlacement.PlacesObject SET [1:1]).
        self._rebase_placements_off_excluded(old_ifc, kept_products)

        # Detach self/mutual space-boundary links on old_ifc to prevent C++ add() recursion
        # crashes and orphaned ConnectionGeometry leaks from cross-storey boundaries.
        boundary_links = self._detach_space_boundary_links(old_ifc)

        for product in old_ifc.by_type("IfcProduct"):
            if product not in kept_products:
                product.Representation = None
                product.ObjectPlacement = None

        if old_ifc.schema == "IFC2X3":
            contexts = list(old_ifc.by_type("IfcProject"))
        else:
            contexts = list(old_ifc.by_type("IfcContext"))

        inverse_elements: list[ifcopenshell.entity_instance] = []
        for entity in contexts:
            inverse_elements.extend(old_ifc.get_inverse(entity))
        for product in kept_products:
            inverse_elements.extend(old_ifc.get_inverse(product))

        # Shared associations can copy unused types before those types are pruned.
        kept_types = {rel.RelatingType for rel in inverse_elements if rel.is_a("IfcRelDefinesByType")}
        for type_obj in old_ifc.by_type("IfcTypeObject"):
            if type_obj not in kept_types:
                type_obj.HasPropertySets = None
                if type_obj.is_a("IfcTypeProduct"):
                    type_obj.RepresentationMaps = None

        for ctx in contexts:
            new_ifc.add(ctx)
            for rep_ctx in getattr(ctx, "RepresentationContexts", None) or ():
                for coop in getattr(rep_ctx, "HasCoordinateOperation", None) or ():
                    new_ifc.add(coop)

        rep_item_map: dict[int, ifcopenshell.entity_instance] = {}
        kept_profiles: dict[int, ifcopenshell.entity_instance] = {}
        kept_new_products: set[ifcopenshell.entity_instance] = set()
        for product in kept_products:
            kept_new_products.add(new_ifc.add(product))
            if product.Representation:
                self._copy_representation_inverses(
                    old_ifc, new_ifc, product.Representation, rep_item_map, kept_profiles
                )

        added_rels: list[ifcopenshell.entity_instance] = []
        seen_inverses: set[int] = set()
        for inv in inverse_elements:
            inv_id = inv.id()
            if inv_id in seen_inverses:
                continue
            seen_inverses.add(inv_id)
            if inv.is_a("IfcProduct") and inv not in kept_products:
                continue
            if inv.is_a("IfcRelationship"):
                if self._has_excluded_required_product(inv, kept_products, schema):
                    continue
                self._clear_excluded_optional_products(inv, kept_products, schema)
            new_ifc.add(inv)
            if inv.is_a("IfcRelationship"):
                added_rels.append(inv)

        kept_new_types = self._copy_asset_and_group_inverses(
            old_ifc, new_ifc, added_rels, kept_products, schema, rep_item_map, kept_profiles
        )

        self._copy_presentation_layers(old_ifc, new_ifc, rep_item_map)

        for product in list(new_ifc.by_type("IfcProduct")):
            if product not in kept_new_products:
                new_ifc.remove(product)

        for type_obj in list(new_ifc.by_type("IfcTypeObject")):
            if type_obj not in kept_new_types:
                new_ifc.remove(type_obj)

        self._remove_invalid_relationships(new_ifc, schema)
        self._remove_empty_groups(new_ifc, schema)
        self._restore_space_boundary_links(new_ifc, boundary_links)
        return new_ifc

    def _get_referenced_spatial_zones(
        self, spatial_elements: set[ifcopenshell.entity_instance]
    ) -> set[ifcopenshell.entity_instance]:
        zones: set[ifcopenshell.entity_instance] = set()
        for spatial in spatial_elements:
            for rel in getattr(spatial, "ReferencesElements", None) or ():
                for el in rel.RelatedElements or ():
                    if el.is_a("IfcSpatialZone"):
                        zones.add(el)
        return zones

    def _get_referenced_grids(
        self, kept_products: set[ifcopenshell.entity_instance]
    ) -> set[ifcopenshell.entity_instance]:
        grids: set[ifcopenshell.entity_instance] = set()
        for product in kept_products:
            placement = getattr(product, "ObjectPlacement", None)
            if not placement or not placement.is_a("IfcGridPlacement"):
                continue
            intersections = [placement.PlacementLocation]
            ref_dir = getattr(placement, "PlacementRefDirection", None)
            if ref_dir and ref_dir.is_a("IfcVirtualGridIntersection"):
                intersections.append(ref_dir)
            for inter in intersections:
                if not inter:
                    continue
                for axis in getattr(inter, "IntersectingAxes", None) or ():
                    for attr in ("PartOfU", "PartOfV", "PartOfW"):
                        for grid in getattr(axis, attr, None) or ():
                            grids.add(grid)
        return grids

    def _rebase_placements_off_excluded(
        self,
        old_ifc: ifcopenshell.file,
        kept_products: set[ifcopenshell.entity_instance],
    ) -> None:
        kept_placements: dict[int, ifcopenshell.entity_instance] = {}
        for product in kept_products:
            pl = getattr(product, "ObjectPlacement", None)
            if pl is not None:
                kept_placements[pl.id()] = pl

        def placement_chain_has_excluded(pl: ifcopenshell.entity_instance) -> bool:
            cur = getattr(pl, "PlacementRelTo", None)
            visited: set[int] = {pl.id()}
            while cur is not None and cur.id() not in visited:
                visited.add(cur.id())
                if cur.id() not in kept_placements:
                    return True
                cur = getattr(cur, "PlacementRelTo", None)
            return False

        def nearest_kept_ancestor(pl: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
            cur = getattr(pl, "PlacementRelTo", None)
            visited: set[int] = {pl.id()}
            while cur is not None and cur.id() not in visited:
                visited.add(cur.id())
                if cur.id() in kept_placements:
                    return cur
                cur = getattr(cur, "PlacementRelTo", None)
            return None

        rebased: list[tuple[ifcopenshell.entity_instance, np.ndarray, Union[ifcopenshell.entity_instance, None]]] = []
        for product in kept_products:
            pl = getattr(product, "ObjectPlacement", None)
            if pl is None or not pl.is_a("IfcLocalPlacement"):
                continue
            if not placement_chain_has_excluded(pl):
                continue
            world_matrix = ifcopenshell.util.placement.get_placement(pl)
            ancestor_pl = nearest_kept_ancestor(pl)
            if ancestor_pl is not None:
                ancestor_matrix = ifcopenshell.util.placement.get_placement(ancestor_pl)
                rel_matrix = np.linalg.inv(ancestor_matrix) @ world_matrix
            else:
                rel_matrix = world_matrix
            rebased.append((pl, rel_matrix, ancestor_pl))

        for pl, rel_matrix, ancestor_pl in rebased:
            pl.PlacementRelTo = ancestor_pl
            pl.RelativePlacement = _matrix_to_axis2_placement_3d(old_ifc, rel_matrix)

    def _detach_space_boundary_links(
        self, old_ifc: ifcopenshell.file
    ) -> list[tuple[str, Union[str, None], Union[str, None]]]:
        links: list[tuple[str, Union[str, None], Union[str, None]]] = []
        for sb in old_ifc.by_type("IfcRelSpaceBoundary"):
            parent = getattr(sb, "ParentBoundary", None)
            corresponding = getattr(sb, "CorrespondingBoundary", None)
            if parent is None and corresponding is None:
                continue
            if sb.GlobalId:
                links.append(
                    (
                        sb.GlobalId,
                        parent.GlobalId if parent is not None else None,
                        corresponding.GlobalId if corresponding is not None else None,
                    )
                )
            if parent is not None:
                sb.ParentBoundary = None
            if corresponding is not None:
                sb.CorrespondingBoundary = None
        return links

    def _restore_space_boundary_links(
        self,
        new_ifc: ifcopenshell.file,
        links: list[tuple[str, Union[str, None], Union[str, None]]],
    ) -> None:
        def safe_by_guid(guid: Union[str, None]) -> Union[ifcopenshell.entity_instance, None]:
            if not guid:
                return None
            try:
                return new_ifc.by_guid(guid)
            except RuntimeError:
                return None

        for sb_guid, parent_guid, corr_guid in links:
            sb = safe_by_guid(sb_guid)
            if sb is None:
                continue
            if parent_guid:
                parent = safe_by_guid(parent_guid)
                if parent is not None:
                    sb.ParentBoundary = parent
            if corr_guid:
                corr = safe_by_guid(corr_guid)
                if corr is not None:
                    sb.CorrespondingBoundary = corr

    def _copy_representation_inverses(
        self,
        old_ifc: ifcopenshell.file,
        new_ifc: ifcopenshell.file,
        root: ifcopenshell.entity_instance,
        rep_item_map: dict[int, ifcopenshell.entity_instance],
        kept_profiles: dict[int, ifcopenshell.entity_instance],
    ) -> None:
        queue: list[ifcopenshell.entity_instance] = [root]
        seen_roots: set[int] = set()
        while queue:
            current = queue.pop()
            if current.id() in seen_roots:
                continue
            seen_roots.add(current.id())
            for item in old_ifc.traverse(current):
                item_id = item.id()
                if item.is_a("IfcRepresentation"):
                    if item_id not in rep_item_map:
                        rep_item_map[item_id] = new_ifc.add(item)
                elif item.is_a("IfcRepresentationItem"):
                    if item_id not in rep_item_map:
                        rep_item_map[item_id] = new_ifc.add(item)
                    for styled in item.StyledByItem or ():
                        new_ifc.add(styled)
                if item.is_a("IfcTessellatedFaceSet"):
                    for attr in ("HasTextures", "HasColours"):
                        for rel in getattr(item, attr, None) or ():
                            new_ifc.add(rel)
                if item.is_a("IfcProfileDef"):
                    kept_profiles[item_id] = item
                if item.is_a("IfcProductDefinitionShape") or item.is_a("IfcRepresentationMap"):
                    for aspect in getattr(item, "HasShapeAspects", None) or ():
                        new_ifc.add(aspect)
                        for aspect_rep in getattr(aspect, "ShapeRepresentations", None) or ():
                            queue.append(aspect_rep)

    def _copy_presentation_layers(
        self,
        old_ifc: ifcopenshell.file,
        new_ifc: ifcopenshell.file,
        rep_item_map: dict[int, ifcopenshell.entity_instance],
    ) -> None:
        if not rep_item_map:
            return
        for layer in old_ifc.by_type("IfcPresentationLayerAssignment"):
            matched_items = [
                rep_item_map[item.id()] for item in (layer.AssignedItems or ()) if item.id() in rep_item_map
            ]
            if not matched_items:
                continue
            if layer.is_a("IfcPresentationLayerWithStyle"):
                copied_styles = [new_ifc.add(s) for s in (layer.LayerStyles or ())]
                new_ifc.create_entity(
                    "IfcPresentationLayerWithStyle",
                    Name=layer.Name,
                    Description=layer.Description,
                    AssignedItems=matched_items,
                    Identifier=layer.Identifier,
                    LayerOn=layer.LayerOn,
                    LayerFrozen=layer.LayerFrozen,
                    LayerBlocked=layer.LayerBlocked,
                    LayerStyles=copied_styles,
                )
            else:
                new_ifc.create_entity(
                    "IfcPresentationLayerAssignment",
                    Name=layer.Name,
                    Description=layer.Description,
                    AssignedItems=matched_items,
                    Identifier=layer.Identifier,
                )

    def _copy_asset_and_group_inverses(
        self,
        old_ifc: ifcopenshell.file,
        new_ifc: ifcopenshell.file,
        added_rels: list[ifcopenshell.entity_instance],
        kept_products: set[ifcopenshell.entity_instance],
        schema: W.schema_definition,
        rep_item_map: dict[int, ifcopenshell.entity_instance],
        kept_profiles: dict[int, ifcopenshell.entity_instance],
    ) -> set[ifcopenshell.entity_instance]:
        material_rels: list[ifcopenshell.entity_instance] = []
        kept_new_types: set[ifcopenshell.entity_instance] = set()
        seen_types: set[int] = set()
        group_queue: list[ifcopenshell.entity_instance] = []
        seen_groups: set[int] = set()

        for rel in added_rels:
            if rel.is_a("IfcRelDefinesByType") and rel.RelatingType:
                t = rel.RelatingType
                if t.id() not in seen_types:
                    seen_types.add(t.id())
                    kept_new_types.add(new_ifc.add(t))
                    for rep_map in getattr(t, "RepresentationMaps", None) or ():
                        self._copy_representation_inverses(old_ifc, new_ifc, rep_map, rep_item_map, kept_profiles)
                    for assoc in getattr(t, "HasAssociations", None) or ():
                        if not self._has_excluded_required_product(assoc, kept_products, schema):
                            self._clear_excluded_optional_products(assoc, kept_products, schema)
                            new_ifc.add(assoc)
                            if assoc.is_a("IfcRelAssociatesMaterial"):
                                material_rels.append(assoc)
            elif rel.is_a("IfcRelAssociatesMaterial"):
                material_rels.append(rel)
            elif rel.is_a("IfcRelAssignsToGroup") and rel.RelatingGroup:
                group_queue.append(rel.RelatingGroup)

        # Traverse retained groups upward (nested group hierarchy), follow structural analysis
        # load references (LoadedBy, ResultForLoadGroup, and nested structural load groups), and
        # copy their properties/associations.
        while group_queue:
            group = group_queue.pop()
            if group.id() in seen_groups:
                continue
            seen_groups.add(group.id())
            new_ifc.add(group)
            if group.is_a("IfcStructuralAnalysisModel"):
                for load_group in getattr(group, "LoadedBy", None) or ():
                    group_queue.append(load_group)
            elif group.is_a("IfcStructuralResultGroup") and getattr(group, "ResultForLoadGroup", None):
                group_queue.append(group.ResultForLoadGroup)
            for inv in old_ifc.get_inverse(group):
                if inv.is_a("IfcRelAssignsToGroup"):
                    # Keep parent group assignments where this group is a member; do not pull in
                    # non-load-group sibling members. For structural load groups (e.g. load
                    # combinations), also descend to child load groups so memberless cases (such
                    # as self-weight-only load cases) and their combination factors survive.
                    if group in (inv.RelatedObjects or ()) and inv.RelatingGroup:
                        new_ifc.add(inv)
                        group_queue.append(inv.RelatingGroup)
                    elif group.is_a("IfcStructuralLoadGroup") and inv.RelatingGroup == group:
                        child_load_groups = [
                            obj for obj in (inv.RelatedObjects or ()) if obj.is_a("IfcStructuralLoadGroup")
                        ]
                        if child_load_groups:
                            new_ifc.add(inv)
                            group_queue.extend(child_load_groups)
                elif inv.is_a("IfcRelDefinesByProperties") or inv.is_a("IfcRelAssociates"):
                    if not self._has_excluded_required_product(inv, kept_products, schema):
                        self._clear_excluded_optional_products(inv, kept_products, schema)
                        new_ifc.add(inv)
                        if inv.is_a("IfcRelAssociatesMaterial"):
                            material_rels.append(inv)
                elif inv.is_a("IfcRelServicesBuildings"):
                    if not self._has_excluded_required_product(inv, kept_products, schema):
                        new_ifc.add(inv)

        seen_assets: set[int] = set()
        is_ifc2x3 = old_ifc.schema == "IFC2X3"

        def copy_material_or_profile_inverses(item: ifcopenshell.entity_instance) -> None:
            item_id = item.id()
            if item_id in seen_assets:
                return
            seen_assets.add(item_id)
            if item.is_a("IfcMaterial") or item.is_a("IfcMaterialDefinition") or item.is_a("IfcProfileDef"):
                for rep in getattr(item, "HasRepresentation", None) or ():
                    new_ifc.add(rep)
                for prop in getattr(item, "HasProperties", None) or ():
                    new_ifc.add(prop)
                inverse = "HasExternalReference" if item.is_a("IfcProfileDef") else "HasExternalReferences"
                for ext_ref in getattr(item, inverse, None) or ():
                    new_ifc.add(ext_ref)
                if is_ifc2x3:
                    if item.is_a("IfcMaterial"):
                        for inv in old_ifc.get_inverse(item):
                            if inv.is_a("IfcMaterialProperties") or inv.is_a("IfcMaterialClassificationRelationship"):
                                new_ifc.add(inv)
                    elif item.is_a("IfcProfileDef"):
                        for inv in old_ifc.get_inverse(item):
                            if inv.is_a("IfcProfileProperties"):
                                new_ifc.add(inv)

        for rel in material_rels:
            if not rel.RelatingMaterial:
                continue
            for item in old_ifc.traverse(rel.RelatingMaterial):
                copy_material_or_profile_inverses(item)

        for profile in kept_profiles.values():
            copy_material_or_profile_inverses(profile)

        return kept_new_types

    def _has_excluded_required_product(
        self,
        rel: ifcopenshell.entity_instance,
        kept_products: set[ifcopenshell.entity_instance],
        schema: W.schema_definition,
    ) -> bool:
        decl = schema.declaration_by_name(rel.is_a()).as_entity()
        attrs = decl.all_attributes()
        is_physical_boundary = (
            rel.is_a("IfcRelSpaceBoundary") and getattr(rel, "PhysicalOrVirtualBoundary", None) == "PHYSICAL"
        )
        for i in range(4, len(rel)):
            val = rel[i]
            if isinstance(val, ifcopenshell.entity_instance) and val.is_a("IfcProduct") and val not in kept_products:
                if not attrs[i].optional():
                    return True
                if is_physical_boundary and attrs[i].name() == "RelatedBuildingElement":
                    return True
        return False

    def _clear_excluded_optional_products(
        self,
        rel: ifcopenshell.entity_instance,
        kept_products: set[ifcopenshell.entity_instance],
        schema: W.schema_definition,
    ) -> None:
        decl = schema.declaration_by_name(rel.is_a()).as_entity()
        attrs = decl.all_attributes()
        for i in range(4, len(rel)):
            val = rel[i]
            if (
                attrs[i].optional()
                and isinstance(val, ifcopenshell.entity_instance)
                and val.is_a("IfcProduct")
                and val not in kept_products
            ):
                rel[i] = None

    def _remove_invalid_relationships(self, new_ifc: ifcopenshell.file, schema: W.schema_definition) -> None:
        attr_cache: dict[str, list[tuple[int, Union[int, None]]]] = {}

        def mandatory_checks(entity_type: str) -> list[tuple[int, Union[int, None]]]:
            if entity_type not in attr_cache:
                decl = schema.declaration_by_name(entity_type).as_entity()
                checks: list[tuple[int, Union[int, None]]] = []
                for idx, attr in enumerate(decl.all_attributes()):
                    if idx < 4 or attr.optional():
                        continue
                    agg = attr.type_of_attribute().as_aggregation_type()
                    min_bound = agg.bound1() if agg is not None else None
                    checks.append((idx, min_bound))
                attr_cache[entity_type] = checks
            return attr_cache[entity_type]

        changed = True
        while changed:
            changed = False
            for rel in list(new_ifc.by_type("IfcRelationship")):
                invalid = False
                is_virtual_boundary = (
                    rel.is_a("IfcRelSpaceBoundary") and getattr(rel, "PhysicalOrVirtualBoundary", None) == "VIRTUAL"
                )
                for idx, min_bound in mandatory_checks(rel.is_a()):
                    val = rel[idx]
                    if val is None:
                        if is_virtual_boundary and idx == 5:
                            continue
                        invalid = True
                        break
                    if min_bound is not None and min_bound > 0 and len(val) < min_bound:
                        invalid = True
                        break
                if invalid:
                    new_ifc.remove(rel)
                    changed = True

    def _is_referenced_load_group(self, group: ifcopenshell.entity_instance) -> bool:
        if not group.is_a("IfcStructuralLoadGroup"):
            return False
        if getattr(group, "LoadGroupFor", None) or getattr(group, "SourceOfResultGroup", None):
            return True
        return any(
            rel.is_a("IfcRelAssignsToGroup") and rel.RelatingGroup and rel.RelatingGroup.is_a("IfcStructuralLoadGroup")
            for rel in (getattr(group, "HasAssignments", None) or ())
        )

    def _remove_empty_groups(self, new_ifc: ifcopenshell.file, schema: W.schema_definition) -> None:
        # Remove groups/systems (e.g. sibling groups pulled in via parent group assignments or
        # systems pulled in via IfcRelServicesBuildings) that lost all surviving members.
        # Keep structural load groups that have no direct action members (e.g. self-weight-only
        # load cases) while they are still referenced by a retained analysis model, result group,
        # or parent structural load group (such as a load combination).
        changed = True
        while changed:
            changed = False
            for group in list(new_ifc.by_type("IfcGroup")):
                if self._is_referenced_load_group(group):
                    continue
                if not getattr(group, "IsGroupedBy", None):
                    for inv in list(new_ifc.get_inverse(group)):
                        if inv.is_a("IfcRelServicesBuildings"):
                            new_ifc.remove(inv)
                    new_ifc.remove(group)
                    changed = True
            if changed:
                self._remove_invalid_relationships(new_ifc, schema)

    def _get_spatial_ancestors(self, storey: ifcopenshell.entity_instance) -> set[ifcopenshell.entity_instance]:
        ancestors: set[ifcopenshell.entity_instance] = set()
        current = storey
        visited: set[int] = {storey.id()}
        while decomposes := getattr(current, "Decomposes", None):
            parent = decomposes[0].RelatingObject
            if parent is None or parent.id() in visited:
                break
            visited.add(parent.id())
            if parent.is_a("IfcProduct"):
                ancestors.add(parent)
            current = parent
        return ancestors

    def _get_spatial_descendants(self, storey: ifcopenshell.entity_instance) -> set[ifcopenshell.entity_instance]:
        descendants: set[ifcopenshell.entity_instance] = set()
        queue = [storey]
        visited: set[int] = {storey.id()}
        while queue:
            current = queue.pop()
            for rel in getattr(current, "IsDecomposedBy", None) or ():
                for child in rel.RelatedObjects or ():
                    if child.id() in visited or child.is_a("IfcBuildingStorey"):
                        continue
                    if child.is_a("IfcSpatialStructureElement") or child.is_a("IfcSpatialElement"):
                        visited.add(child.id())
                        descendants.add(child)
                        queue.append(child)
        return descendants

    def _resolve_spatial_container(
        self,
        product: ifcopenshell.entity_instance,
        cache: dict[int, Union[ifcopenshell.entity_instance, None]],
    ) -> Union[ifcopenshell.entity_instance, None]:
        pid = product.id()
        if pid in cache:
            return cache[pid]

        trail: list[int] = []
        visited: set[int] = set()
        current: Union[ifcopenshell.entity_instance, None] = product
        result: Union[ifcopenshell.entity_instance, None] = None

        while current is not None:
            cid = current.id()
            if cid in cache:
                result = cache[cid]
                break
            if cid in visited:
                break
            visited.add(cid)
            trail.append(cid)

            if current.is_a("IfcBuildingStorey"):
                result = current
                break

            if current.is_a("IfcSpatialStructureElement") or current.is_a("IfcSpatialElement"):
                # Walk spatial decomposition to see if this space belongs to a storey;
                # otherwise return the spatial element itself (e.g. IfcBuilding / IfcSite).
                ancestor = current
                spatial_visited: set[int] = {cid}
                found_storey = None
                while decomposes := getattr(ancestor, "Decomposes", None):
                    parent = decomposes[0].RelatingObject
                    if parent is None or parent.id() in spatial_visited:
                        break
                    spatial_visited.add(parent.id())
                    if parent.is_a("IfcBuildingStorey"):
                        found_storey = parent
                        break
                    ancestor = parent
                result = found_storey if found_storey is not None else current
                break

            next_entity = None
            if contained := getattr(current, "ContainedInStructure", None):
                next_entity = contained[0].RelatingStructure
            elif decomposes := getattr(current, "Decomposes", None):
                next_entity = decomposes[0].RelatingObject
            elif nests := getattr(current, "Nests", None):
                next_entity = nests[0].RelatingObject
            elif fills := getattr(current, "FillsVoids", None):
                next_entity = fills[0].RelatingOpeningElement
            elif voids := getattr(current, "VoidsElements", None):
                next_entity = voids[0].RelatingBuildingElement
            elif projects := getattr(current, "ProjectsElements", None):
                next_entity = projects[0].RelatingElement
            elif adheres := getattr(current, "AdheresToElement", None):
                next_entity = adheres[0].RelatingElement
            elif covers_spaces := getattr(current, "CoversSpaces", None):
                rel = covers_spaces[0]
                # IFC2X3 uses RelatedSpace; IFC4+ renamed it to RelatingSpace.
                next_entity = getattr(rel, "RelatingSpace", None) or getattr(rel, "RelatedSpace", None)
            elif covers_elements := getattr(current, "CoversElements", None):
                next_entity = covers_elements[0].RelatingBuildingElement
            elif covers := getattr(current, "Covers", None):
                # IFC2X3 inverse for IfcRelCoversBldgElements.
                next_entity = covers[0].RelatingBuildingElement
            elif flow_ctrl := getattr(current, "AssignedToFlowElement", None):
                next_entity = flow_ctrl[0].RelatingFlowElement
            elif port_rels := getattr(current, "ContainedIn", None):
                for rel in port_rels:
                    if rel.is_a("IfcRelConnectsPortToElement"):
                        next_entity = rel.RelatedElement
                        break

            current = next_entity

        for tid in trail:
            cache[tid] = result
        return result

    def _should_keep_product(
        self,
        product: ifcopenshell.entity_instance,
        storey: ifcopenshell.entity_instance,
        kept_spatial: set[ifcopenshell.entity_instance],
        spatial_ancestors: set[ifcopenshell.entity_instance],
        cache: dict[int, Union[ifcopenshell.entity_instance, None]],
    ) -> bool:
        if product.is_a("IfcSpatialStructureElement") or product.is_a("IfcSpatialElement"):
            return product in kept_spatial
        container = self._resolve_spatial_container(product, cache)
        if product.is_a("IfcElement") or product.is_a("IfcPort"):
            return container == storey
        return container == storey or container in spatial_ancestors or container is None

    def is_in_storey(self, element: ifcopenshell.entity_instance, storey: ifcopenshell.entity_instance) -> bool:
        container = self._resolve_spatial_container(element, {})
        return container is not None and container.is_a("IfcBuildingStorey") and container.GlobalId == storey.GlobalId
