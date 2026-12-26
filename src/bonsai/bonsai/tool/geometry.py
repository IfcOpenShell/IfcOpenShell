# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.

from __future__ import annotations

import hashlib
import logging
import multiprocessing
import struct
from collections import defaultdict
from collections.abc import Generator, Iterable, Iterator
from contextlib import contextmanager
from math import pi, radians
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    Optional,
    TypeGuard,
    Union,
    get_args,
)

import bmesh
import bpy
import ifcopenshell
import ifcopenshell.api.boundary
import ifcopenshell.api.geometry
import ifcopenshell.api.grid
import ifcopenshell.api.layer
import ifcopenshell.api.material
import ifcopenshell.api.group
import ifcopenshell.api.profile
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.style
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.ifcopenshell_wrapper as W
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.shape_builder
import ifcopenshell.util.system
import ifcopenshell.util.unit
import numpy as np
import numpy.typing as npt
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from typing_extensions import TypeIs

import bonsai.bim.helper
import bonsai.bim.import_ifc
import bonsai.core.connection
import bonsai.core.drawing
import bonsai.core.geometry
import bonsai.core.root
import bonsai.core.spatial
import bonsai.core.style
import bonsai.core.system
import bonsai.core.tool
import bonsai.tool as tool

if TYPE_CHECKING:
    from bonsai.bim.module.geometry.prop import (
        BIMGeometryProperties,
        BIMObjectGeometryProperties,
    )
    from bonsai.bim.prop import BIMMeshProperties


class Geometry(bonsai.core.tool.Geometry):
    @classmethod
    def get_geometry_props(cls) -> BIMGeometryProperties:
        return bpy.context.scene.BIMGeometryProperties

    @classmethod
    def get_object_geometry_props(cls, object: bpy.types.Object) -> BIMObjectGeometryProperties:
        return object.BIMGeometryProperties

    @classmethod
    def get_mesh_props(cls, mesh: TYPES_WITH_MESH_PROPERTIES) -> BIMMeshProperties:
        return mesh.BIMMeshProperties

    @classmethod
    def change_object_data(cls, obj: bpy.types.Object, data: bpy.types.ID, is_global: bool = False) -> None:
        if is_global:
            cls.replace_object_data_globally(obj.data, data)
        else:
            obj.data = data

    @classmethod
    def replace_object_data_globally(cls, old_data: bpy.types.ID, new_data: bpy.types.ID) -> None:
        if getattr(old_data, "is_editmode", None):
            raise Exception("user_remap is not supported for meshes in EDIT mode")
        old_data.user_remap(new_data)

    @classmethod
    def has_axis_representation(cls, element: ifcopenshell.entity_instance) -> bool:
        """True if the element carries a shape representation whose
        RepresentationIdentifier is 'Axis'. Elements without one cannot be
        projected to an unambiguous 1D path; callers that draw schematic axis
        overlays must skip them rather than fall back to mesh-derived geometry."""
        product_rep = getattr(element, "Representation", None)
        if product_rep is None:
            return False
        for rep in product_rep.Representations:
            if getattr(rep, "RepresentationIdentifier", None) == "Axis":
                return True
        return False

    # Per-host work coalesced by `batch_host_recut`. Keys are voided element ifc ids;
    # dict insertion preserves call ordering. Recut values store the representation at
    # enqueue time, but the drain re-reads `get_active_representation` so the recut
    # always reflects current IFC state.
    _host_batch_depth: int = 0
    _host_recut_queue: dict[int, tuple[bpy.types.Object, ifcopenshell.entity_instance]] = {}
    _host_update_queue: dict[int, bpy.types.Object] = {}

    @classmethod
    @contextmanager
    def batch_host_recut(cls) -> Generator[None]:
        """Coalesce host body work — `recut_host` and `update_host_representation`
        calls inside the with-block enqueue by voided element id. On the outermost
        exit: every host's `update_representation` runs first (writes Blender mesh
        back to IFC), then every host's `switch_representation` runs (reads IFC +
        openings → Blender mesh). The two-phase order matters: a recut that ran
        before the matching update_representation would re-tessellate against stale
        IFC, losing the user's edits.

        Nests safely — only the outermost exit drains. The depth counter and queues
        are reset on exit even if the body raises."""
        cls._host_batch_depth += 1
        try:
            yield
        finally:
            cls._host_batch_depth -= 1
            if cls._host_batch_depth == 0:
                update_queue = cls._host_update_queue
                recut_queue = cls._host_recut_queue
                cls._host_update_queue = {}
                cls._host_recut_queue = {}
                for voided_obj in update_queue.values():
                    try:
                        if not voided_obj or not voided_obj.data:
                            continue
                    except ReferenceError:
                        # Blender object was deleted while the batch was open
                        # (e.g. user removed it via the outliner mid-op).
                        continue
                    if tool.Ifc.get_entity(voided_obj) is None:
                        continue
                    bpy.ops.bim.update_representation(obj=voided_obj.name)
                for voided_obj, _ in recut_queue.values():
                    try:
                        if not voided_obj or not voided_obj.data:
                            continue
                    except ReferenceError:
                        continue
                    if tool.Ifc.get_entity(voided_obj) is None:
                        continue
                    current_rep = cls.get_active_representation(voided_obj)
                    if current_rep is None:
                        continue
                    bonsai.core.geometry.switch_representation(
                        tool.Ifc, cls, obj=voided_obj, representation=current_rep
                    )

    @classmethod
    def recut_host(cls, voided_obj: bpy.types.Object, representation: ifcopenshell.entity_instance) -> None:
        """Recut a host's body representation. Inside `batch_host_recut`, enqueues
        by voided element id; outside, fires `switch_representation` directly."""
        if cls._host_batch_depth > 0:
            element = tool.Ifc.get_entity(voided_obj)
            if element is not None:
                cls._host_recut_queue[element.id()] = (voided_obj, representation)
            return
        bonsai.core.geometry.switch_representation(tool.Ifc, cls, obj=voided_obj, representation=representation)

    @classmethod
    def update_host_representation(cls, voided_obj: bpy.types.Object) -> None:
        """Run `bim.update_representation` on a host. Inside `batch_host_recut`,
        enqueues by voided element id; outside, fires the operator directly."""
        if cls._host_batch_depth > 0:
            element = tool.Ifc.get_entity(voided_obj)
            if element is not None:
                cls._host_update_queue[element.id()] = voided_obj
            return
        bpy.ops.bim.update_representation(obj=voided_obj.name)

    @classmethod
    def has_axis_representation(cls, element: ifcopenshell.entity_instance) -> bool:
        """True if the element carries a shape representation whose
        RepresentationIdentifier is 'Axis'. Elements without one cannot be
        projected to an unambiguous 1D path; callers that draw schematic axis
        overlays must skip them rather than fall back to mesh-derived geometry."""
        product_rep = getattr(element, "Representation", None)
        if product_rep is None:
            return False
        for rep in product_rep.Representations:
            if getattr(rep, "RepresentationIdentifier", None) == "Axis":
                return True
        return False

    @classmethod
    def get_body_representation(cls, element: ifcopenshell.entity_instance) -> ifcopenshell.entity_instance | None:
        """The element's ``Model/Body/MODEL_VIEW`` representation, or ``None``.
        Single source for the ``(context, identifier, target_view)`` triple used
        by every body-geometry reader across walls, slabs, doors, openings, and
        feature decorators."""
        return ifcopenshell.util.representation.get_representation(element, "Model", "Body", "MODEL_VIEW")

    @classmethod
    def clear_modifiers(cls, obj: bpy.types.Object) -> None:
        for modifier in obj.modifiers:
            obj.modifiers.remove(modifier)

    @classmethod
    def _group_edges_into_loops(cls, edges) -> list[list]:
        """Group an edge set into connected components by shared vertices.

        Each returned group is a list of edges that share at least one
        vertex chain. A hollow profile's bisect produces two disjoint
        loops (outer ring + inner ring) — grouping splits them so each
        can be filled independently as a separate cap face, rather than
        ``contextual_create`` welding them into one solid outer face
        with the inner loop demoted to interior decoration.
        """
        edge_set = set(edges)
        visited: set = set()
        groups: list[list] = []
        for start in edges:
            if start in visited:
                continue
            group: list = []
            stack: list = [start]
            while stack:
                e = stack.pop()
                if e in visited:
                    continue
                visited.add(e)
                group.append(e)
                for v in e.verts:
                    for adj in v.link_edges:
                        if adj in edge_set and adj not in visited:
                            stack.append(adj)
            groups.append(group)
        return groups

    @classmethod
    def bisect_and_cap(
        cls,
        bm,
        planes_local,
        *,
        tag_layer_name: str = "bbim_cap",
        dist: float = 1e-4,
        weld_dist: float = 1e-5,
    ):
        """Clip ``bm`` against each ``(plane_co, plane_no)`` and fill the cuts.

        Per plane, ``bmesh.ops.bisect_plane(clear_outer=True)`` discards
        the outside half-space and ``bmesh.ops.contextual_create`` fills
        the resulting cut edges with cap faces tagged via a BMesh int
        layer so the tag propagates to any split-children from subsequent
        planes. After all planes, near-coincident vertices are welded
        (``weld_dist``) so adjacent caps from the same cross-section
        merge cleanly.

        Callers are responsible for input mesh quality. Non-watertight
        inputs (terrain, single-shell surfaces) may produce degenerate
        cap faces; that's an accepted user-supplied data limitation.

        Returns the cap-tag BMLayerItem, or ``None`` if ``bm`` is empty.
        """
        import bmesh

        if not bm.faces:
            return None

        # Pre-weld nearby verts: T-junctions in messy IFC meshes (a third
        # vertex sitting in the middle of an edge from a Boolean
        # operation) make the bisect cut terminate early, leaving open
        # loops that no fill op can close. Welding the T-junction's
        # near-coincident vertex into the host edge before bisecting
        # turns the cut into a closed loop.
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=max(weld_dist, 1e-4))

        cap_layer = bm.faces.layers.int.new(tag_layer_name)
        for plane_co, plane_no in planes_local:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            if not geom:
                break
            results = bmesh.ops.bisect_plane(
                bm,
                geom=geom,
                dist=dist,
                plane_co=plane_co,
                plane_no=plane_no,
                clear_outer=True,
            )
            cut_edges = [e for e in results["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if not cut_edges:
                continue
            # Group cut edges into connected components BEFORE filling.
            # Feeding ``contextual_create`` all edges at once (outer +
            # inner of a hollow profile) makes it create a SINGLE outer
            # face and treat inner edges as decoration — collapsing the
            # hole. Filling each connected loop separately produces one
            # cap face per ring.
            for loop_edges in cls._group_edges_into_loops(cut_edges):
                try:
                    fill = bmesh.ops.contextual_create(bm, geom=loop_edges)
                except (RuntimeError, TypeError):
                    continue
                for f in fill.get("faces", []):
                    if isinstance(f, bmesh.types.BMFace) and f.is_valid:
                        f[cap_layer] = 1

        if weld_dist > 0.0:
            bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=weld_dist)
        return cap_layer

    @classmethod
    def clear_scale(cls, obj: bpy.types.Object) -> None:
        """Apply and clear object scale.

        If it's a mesh object, scale will be applied to it's mesh.
        Note that clearing scale has no impact on cameras.
        """
        if cls.is_scaled(obj):
            if not obj.data:
                location, rotation, _ = obj.matrix_world.decompose()
                obj.matrix_world = Matrix.Translation(location) @ rotation.to_matrix().to_4x4()
                obj.matrix_world.normalize()
            elif obj.data.users == 1:
                context_override = {}
                context_override["object"] = context_override["active_object"] = obj
                context_override["selected_objects"] = context_override["selected_editable_objects"] = [obj]
                with bpy.context.temp_override(**context_override):
                    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            else:
                obj.scale = Vector((1.0, 1.0, 1.0))

    @classmethod
    def delete_data(cls, data: bpy.types.Mesh) -> None:
        # Try except is faster than isinstance
        try:
            bpy.data.meshes.remove(data)
        except TypeError:
            try:
                bpy.data.curves.remove(data)
            except TypeError:
                bpy.data.cameras.remove(data)

    @classmethod
    def is_locked(cls, element: ifcopenshell.entity_instance) -> bool:
        if element.is_a("IfcProject"):
            return True
        elif tool.Root.is_spatial_element(element) and tool.Spatial.get_spatial_props().is_locked:
            return True
        elif (
            element.is_a("IfcPositioningElement") or element.is_a("IfcGrid") or element.is_a("IfcGridAxis")
        ) and tool.Spatial.get_grid_props().is_locked:
            return True
        return False

    @classmethod
    def lock_object(cls, obj: bpy.types.Object) -> None:
        obj.lock_location = (True, True, True)
        obj.lock_rotation = (True, True, True)
        obj.lock_rotation_w = True
        obj.lock_rotations_4d = True

    @classmethod
    def unlock_object(cls, obj: bpy.types.Object) -> None:
        obj.lock_location = (False, False, False)
        obj.lock_rotation = (False, False, False)
        obj.lock_rotation_w = False
        obj.lock_rotations_4d = False

    @classmethod
    def lock_scale(cls, obj: bpy.types.Object) -> None:
        obj.lock_scale = (True, True, True)

    @classmethod
    def unlock_scale(cls, obj: bpy.types.Object) -> None:
        obj.lock_scale = (False, False, False)

    @classmethod
    def lock_rotation(
        cls,
        obj: bpy.types.Object,
        x: bool = False,
        y: bool = False,
        z: bool = False,
    ) -> None:
        obj.lock_rotation = (x, y, z)

    @classmethod
    def unlock_scale_object_with_openings(cls, obj: bpy.types.Object) -> None:
        element = tool.Ifc.get_entity(obj)
        queue = {element}
        while queue:
            element = queue.pop()
            if getattr(element, "HasOpenings", None):
                # Part still has openings, keep it locked.
                continue
            obj = tool.Ifc.get_object(element)
            cls.unlock_scale(obj)
            queue.update(new_parts := set(ifcopenshell.util.element.get_parts(element)))

    @classmethod
    def delete_ifc_item(cls, obj: bpy.types.Object) -> None:
        """Delete IfcRepresentationItem's Object."""
        props = tool.Geometry.get_geometry_props()
        if len(props.item_objs) == 1:
            return
        for i, item_obj in enumerate(props.item_objs):
            if item_obj.obj == obj:
                props.item_objs.remove(i)
                break
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        item_id = tool.Geometry.get_mesh_props(mesh).ifc_definition_id
        try:
            item = tool.Ifc.get().by_id(item_id)
        except RuntimeError:
            # Entity already deleted (e.g. removed as part of a sibling boolean collapse).
            bpy.data.objects.remove(obj)
            return
        rep_obj = props.representation_obj
        assert (rep_obj := props.representation_obj) and (rep_element := tool.Ifc.get_entity(rep_obj))
        cls.remove_representation_item(item, rep_element)
        cls.reload_representation(props.representation_obj)
        bpy.data.objects.remove(obj)

    @classmethod
    def delete_ifc_object(
        cls,
        obj: bpy.types.Object,
        batch_being_deleted_ids: Optional[set[int]] = None,
    ) -> None:
        ifc_file = tool.Ifc.get()
        element = tool.Ifc.get_entity(obj)
        if not element:
            return
        # Cascade connection-rel teardown — symmetric to bim.disconnect_elements.
        # When a slab connected to a wall via IfcRelConnectsElements(TOP) is deleted,
        # the wall's trim booleans + BBIM_Boolean pset would otherwise be orphaned.
        # skip_elem_recreate is always True here because we're inside delete: the
        # element is about to vanish, so re-extruding it would be wasted work.
        # skip_partner_recreate fires only when the partner is also queued in the
        # same OverrideDelete batch.
        if element.is_a("IfcRoot"):
            skip_ids = batch_being_deleted_ids or set()
            for subject, kind, partner in tool.Connection.find_rels_for_element(element):
                bonsai.core.connection.disconnect_rel(
                    tool.Ifc,
                    tool.Geometry,
                    tool.Model,
                    tool.Connection,
                    subject=subject,
                    kind=kind,
                    elem=element,
                    partner=partner,
                    skip_elem_recreate=True,
                    skip_partner_recreate=(partner.id() in skip_ids),
                )
        if element.is_a("IfcAnnotation"):
            if element.ObjectType == "DRAWING":
                return bonsai.core.drawing.remove_drawing(tool.Ifc, tool.Drawing, drawing=element)
            elif tool.Drawing.is_auto_annotation(element):
                return  # For now, these are special referenced objects and cannot be deleted. Exclude instead.
        elif element.is_a("IfcRelSpaceBoundary"):
            ifcopenshell.api.boundary.remove_boundary(ifc_file, boundary=element)
            tool.Boundary.undecorate_boundary(obj)
            return bpy.data.objects.remove(obj)
        elif element.is_a("IfcGridAxis"):
            # Deleting the last W axis is OK
            if ((grid := element.PartOfU) and len(grid[0].UAxes) == 1) or (
                (grid := element.PartOfV) and len(grid[0].VAxes) == 1
            ):
                return
            ifcopenshell.api.grid.remove_grid_axis(ifc_file, axis=element)
            return bpy.data.objects.remove(obj)
        elif element.is_a("IfcGrid"):
            axes = list(element.UAxes or []) + list(element.VAxes or []) + list(element.WAxes or [])
            for axis in axes:
                if axis_obj := tool.Ifc.get_object(axis):
                    bpy.data.objects.remove(axis_obj)
                ifcopenshell.api.grid.remove_grid_axis(ifc_file, axis=axis)

        collection = tool.Blender.get_object_bim_props(obj).collection
        if collection:
            parent = ifcopenshell.util.element.get_aggregate(element)

            # Fallback to the aggregate as a new default container instead of resetting it.
            if tool.Root.get_default_container() == element and parent and not parent.is_a("IfcProject"):
                tool.Spatial.set_default_container(parent)

            if not parent:
                parent = ifcopenshell.util.element.get_container(element)
            if parent:
                parent_obj = tool.Ifc.get_object(parent)
                if parent_obj:
                    parent_collection = tool.Blender.get_object_bim_props(parent_obj).collection
                    for child in collection.children:
                        parent_collection.children.link(child)
                    for child_object in collection.objects:
                        parent_collection.objects.link(child_object)
            bpy.data.collections.remove(collection)
        if getattr(element, "FillsVoids", None):
            bpy.ops.bim.remove_filling(filling=element.id())

        if element.is_a("IfcOpeningElement"):
            if element.HasFillings:
                for rel in element.HasFillings:
                    bpy.ops.bim.remove_filling(filling=rel.RelatedBuildingElement.id())
            else:
                if element.VoidsElements:
                    bpy.ops.bim.remove_opening(opening_id=element.id())
        else:
            is_spatial = tool.Root.is_spatial_element(element)
            if getattr(element, "HasOpenings", None):
                for rel in element.HasOpenings:
                    bpy.ops.bim.remove_opening(opening_id=rel.RelatedOpeningElement.id())
            for port in ifcopenshell.util.system.get_ports(element):
                bonsai.core.system.remove_port(tool.Ifc, tool.System, port=port)

            occurrences: list[ifcopenshell.entity_instance] = []
            if element.is_a("IfcTypeProduct"):
                occurrences = ifcopenshell.util.element.get_types(element)
            ifcopenshell.api.root.remove_product(ifc_file, product=element)

            def get_active_representation_not_strict(
                obj: bpy.types.Object,
            ) -> Union[ifcopenshell.entity_instance, None]:
                if (
                    (data := obj.data)
                    and isinstance(data, Geometry.TYPES_WITH_MESH_PROPERTIES)
                    and (ifc_id := tool.Geometry.get_mesh_props(data).ifc_definition_id)
                ):
                    return tool.Ifc.get_entity_by_id(ifc_id)

            # Removing unused Blender mesh representation.
            data = obj.data
            if tool.Geometry.has_mesh_properties(data) and get_active_representation_not_strict(obj) is None:
                # If it's was a type, need to be careful not to remove still used mesh
                # as it would implicitly remove all Blender objects-users.
                data_to_remove: set[Geometry.TYPES_WITH_MESH_PROPERTIES] = {data}
                for occurrence in occurrences:
                    occ_obj = tool.Ifc.get_object(occurrence)
                    assert isinstance(occ_obj, bpy.types.Object)
                    occ_data = occ_obj.data
                    assert isinstance(occ_data, Geometry.TYPES_WITH_MESH_PROPERTIES)

                    occ_repr = get_active_representation_not_strict(occ_obj)
                    if occ_repr is not None:
                        continue
                    # In theory we could look for another representation that object might have
                    # but it occurs pretty rare.
                    cls.recreate_object_with_data(occ_obj, None)
                    data_to_remove.add(occ_data)
                for data_ in data_to_remove:
                    tool.Blender.remove_data_block(data_)

            if is_spatial:
                bonsai.core.spatial.import_spatial_decomposition(tool.Spatial)
        try:
            obj.name
            props = tool.Geometry.get_geometry_props()
            if props.representation_obj == obj:
                props.representation_obj = None
            bpy.data.objects.remove(obj)
        except:
            pass

    @classmethod
    def dissolve_triangulated_edges(cls, obj: bpy.types.Object) -> None:
        # AdvancedBreps may contain non-faceted, curved faces (e.g. as part of
        # a cylinder) so dissolving edges should not be allowed.
        mesh = obj.data
        assert isinstance(mesh, Geometry.TYPES_WITH_MESH_PROPERTIES)
        mesh_element = tool.Ifc.get().by_id(tool.Geometry.get_mesh_props(mesh).ifc_definition_id)
        if (
            (
                mesh_element.is_a("IfcShapeRepresentation")
                and ifcopenshell.util.representation.resolve_representation(mesh_element).RepresentationType
                == "AdvancedBrep"
            )
            or mesh_element.is_a("IfcAdvancedBrep")
            or not obj.data
        ):
            return

        if not isinstance(mesh, bpy.types.Mesh):
            return

        if hasattr(mesh, "attributes") and (ios_edges_attribute := mesh.attributes.get("ios_edges")):
            # Edges from a forced triangulation are stored as True in a boolean attribute on the mesh
            bm = bmesh.new()
            bm.from_mesh(mesh)
            edges_to_dissolve = [e for i, e in enumerate(bm.edges) if not ios_edges_attribute.data[i].value]
            bmesh.ops.dissolve_edges(bm, edges=edges_to_dissolve)
            bm.to_mesh(mesh)
            bm.free()
        elif "ios_edges" in mesh:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            edges_to_keep = set(map(frozenset, mesh["ios_edges"]))
            edges_to_dissolve = []
            for edge in bm.edges:
                if frozenset([vert.index for vert in edge.verts]) not in edges_to_keep:
                    edges_to_dissolve.append(edge)
            bmesh.ops.dissolve_edges(bm, edges=edges_to_dissolve)
            bm.to_mesh(mesh)
            bm.free()
            del mesh["ios_edges"]

    @classmethod
    def get_dissolved_edges(
        cls,
        mesh: bpy.types.Mesh,
        angle_limit: float = radians(1.0),
    ) -> tuple[list[Vector], list[tuple[int, int]]]:
        # Read-only on `mesh`: builds a throwaway bmesh, dissolves coplanar
        # edges while preserving material seams, returns wire-overlay data.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.dissolve_limit(
            bm,
            angle_limit=angle_limit,
            verts=bm.verts,
            edges=bm.edges,
            delimit={"MATERIAL"},
        )
        bm.verts.index_update()
        verts = [v.co.copy() for v in bm.verts]
        edges = [(e.verts[0].index, e.verts[1].index) for e in bm.edges]
        bm.free()
        return verts, edges

    @classmethod
    def apply_item_ids_as_vertex_groups(cls, obj: bpy.types.Object) -> None:
        """Save mesh-object item_ids as vertex groups in format 'ios_item_id_xxxx'.

        Since ios_item_ids are item ids for original faces (triangulated),
        this method should be used before `dissolve_triangulated_edges`."""

        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        # I guess, they're already applied.
        if "ios_item_ids" not in mesh:
            return

        # Just to be safe.
        if "ios_edges" not in mesh:
            raise Exception("Triangulated edges are already dissolved, cannot aply item ids.")

        polygon_verts = np.empty(len(mesh.polygons) * 3, dtype="I")
        mesh.polygons.foreach_get("vertices", polygon_verts)
        polygon_verts = polygon_verts.reshape(-1, 3)

        ios_item_ids: list[int] = mesh["ios_item_ids"]
        vertices_by_item_ids = defaultdict(list[int])
        for i, item_id in enumerate(ios_item_ids):
            # .tolist() as VertexGroup.add() is not ready for uints.
            vertices_by_item_ids[item_id].extend(polygon_verts[i].tolist())

        for item_id, verts in vertices_by_item_ids.items():
            vg = obj.vertex_groups.new(name=f"ios_item_id_{item_id}")
            vg.add(verts, weight=1.0, type="ADD")

        del mesh["ios_item_ids"]

    @classmethod
    def does_representation_id_exist(cls, representation_id: int) -> bool:
        try:
            tool.Ifc.get().by_id(representation_id)
            return True
        except:
            return False

    @classmethod
    def duplicate_object_data(cls, obj: bpy.types.Object) -> Union[bpy.types.ID, None]:
        if obj.data:
            return obj.data.copy()

    @classmethod
    def generate_2d_box_mesh(cls, obj: bpy.types.Object, axis: Literal["X", "Y", "Z"] = "Z") -> bpy.types.Mesh:
        bm = bmesh.new()
        verts = [Vector(corner) for corner in obj.bound_box]
        if axis == "Z":
            verts = [verts[i] for i in [0, 4, 7, 3]]
            for v in verts:
                v.z = 0
        elif axis == "Y":
            verts = [verts[i] for i in [0, 4, 5, 1]]
            for v in verts:
                v.y = 0
        elif axis == "X":
            verts = [verts[i] for i in [4, 7, 6, 5]]
            for v in verts:
                v.x = 0
        bm.faces.new([bm.verts.new(v) for v in verts])

        mesh = bpy.data.meshes.new(name="tmp")
        bm.to_mesh(mesh)
        bm.free()
        return mesh

    @classmethod
    def generate_3d_box_mesh(cls, obj: bpy.types.Object) -> bpy.types.Mesh:
        bm = bmesh.new()
        verts = [bm.verts.new(Vector(corner)) for corner in obj.bound_box]

        bm.faces.new([verts[i] for i in [0, 3, 7, 4]])
        bm.faces.new([verts[i] for i in [0, 1, 2, 3]])
        bm.faces.new([verts[i] for i in [0, 4, 5, 1]])
        bm.faces.new([verts[i] for i in [4, 7, 6, 5]])
        bm.faces.new([verts[i] for i in [7, 3, 2, 6]])
        bm.faces.new([verts[i] for i in [1, 5, 6, 2]])

        mesh = bpy.data.meshes.new(name="tmp")
        bm.to_mesh(mesh)
        bm.free()
        return mesh

    @classmethod
    def generate_outline_mesh(cls, obj: bpy.types.Object, axis: Literal["+Z", "-Y"] = "+Z") -> bpy.types.Mesh:
        def get_visible_faces(
            obj: bpy.types.Object, bm: bmesh.types.BMesh, axis: Literal["+Z", "-Y"] = "+Z"
        ) -> list[bmesh.types.BMFace]:
            # A visible face is any face with the normal facing the axis and
            # its centroid not obscured (tested via raycasting) by any other
            # face.
            distance = max(obj.dimensions.xyz)
            min_y, max_z = None, None
            if axis == "+Z":
                max_z = max([co[2] for co in obj.bound_box]) + 0.002
                direction = Vector((0, 0, -1))
            elif axis == "-Y":
                min_y = max([co[2] for co in obj.bound_box]) - 0.002
                direction = Vector((0, 1, 0))
            depsgraph = bpy.context.evaluated_depsgraph_get()
            visible_faces = []
            face_offset = obj.matrix_world.to_quaternion() @ Vector((0, 0, distance))
            global_direction = obj.matrix_world.to_quaternion() @ direction
            for face in bm.faces:
                if direction.dot(face.normal) > 0:
                    continue
                if axis == "+Z":
                    assert max_z is not None
                    face_centroid_at_max = Vector((*face.calc_center_median().xy, max_z))
                elif axis == "-Y":
                    assert min_y is not None
                    centroid = face.calc_center_median()
                    face_centroid_at_max = Vector((centroid.x, min_y, centroid.z))
                face_centroid_at_max = obj.matrix_world @ face_centroid_at_max
                hit, loc, norm, idx, o, mw = bpy.context.scene.ray_cast(
                    depsgraph, face_centroid_at_max, global_direction, distance=distance
                )
                if o != obj or idx == face.index:
                    visible_faces.append(face)
            return visible_faces

        def get_contour_edges(visible_faces: list[bmesh.types.BMFace]) -> list[bmesh.types.BMEdge]:
            # A contour is any edge where one face is visible and the other isn't.
            contour_edges = []
            for face in visible_faces:
                for edge in face.edges:
                    total_linked_faces = len(edge.link_faces)
                    if total_linked_faces == 1:
                        contour_edges.append(edge)
                    elif total_linked_faces == 2:
                        other_face = edge.link_faces[0] if edge.link_faces[1] == face else edge.link_faces[1]
                        if other_face not in visible_faces:
                            contour_edges.append(edge)
            return contour_edges

        def get_crease_edges(visible_faces: list[bmesh.types.BMFace], threshold: float) -> list[bmesh.types.BMEdge]:
            # A crease is any edge with a face angle greater than a threshold.
            crease_edges = []
            for face in visible_faces:
                for edge in face.edges:
                    if len(edge.link_faces) == 2:
                        angle = edge.link_faces[0].normal.angle(edge.link_faces[1].normal)
                        if abs(angle) > threshold:
                            crease_edges.append(edge)
            return crease_edges

        # Calculate outline edges
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        visible_faces = get_visible_faces(obj, bm, axis=axis)
        outline_edges = set(get_contour_edges(visible_faces))
        outline_edges.update(get_crease_edges(visible_faces, radians(60)))

        # Copy outline edges to new bmesh
        bm.to_mesh(obj.data)
        bm_new = bmesh.new()
        vert_map = {}

        for edge in outline_edges:
            verts = []
            for vert in edge.verts:
                if vert not in vert_map:
                    new_vert = bm_new.verts.new(vert.co)
                    vert_map[vert] = new_vert
                verts.append(vert_map[vert])
            bm_new.edges.new(verts)

        # Flatten along axis in new bmesh
        for vert in bm_new.verts:
            if axis == "+Z":
                vert.co.z = 0
            elif axis == "-Y":
                vert.co.y = 0

        # Convert new bmesh to new mesh
        new_mesh = bpy.data.meshes.new("tmp")
        bm_new.to_mesh(new_mesh)

        bm_new.free()
        bm.free()

        return new_mesh

    @classmethod
    def get_active_representation(cls, obj: bpy.types.Object) -> Union[ifcopenshell.entity_instance, None]:
        """:return: IfcRepresentation/IfcRepresentationItem or None"""
        if (
            (data := obj.data)
            and isinstance(data, Geometry.TYPES_WITH_MESH_PROPERTIES)
            and (ifc_id := tool.Geometry.get_mesh_props(data).ifc_definition_id)
        ):
            try:
                return tool.Ifc.get().by_id(ifc_id)
            except RuntimeError:
                # Stale id: a representation rebuild freed the old entity
                # while obj.data still tracks its id. Treated as "no active
                # representation" — same contract as a mesh with id 0.
                return None

    @classmethod
    def get_data_representation(cls, data: bpy.types.ID) -> ifcopenshell.entity_instance | None:
        if isinstance(data, Geometry.TYPES_WITH_MESH_PROPERTIES) and (
            ifc_id := tool.Geometry.get_mesh_props(data).ifc_definition_id
        ):
            return tool.Ifc.get().by_id(ifc_id)

    @classmethod
    def get_active_representation_context(cls, obj: bpy.types.Object) -> ifcopenshell.entity_instance:
        active_representation = tool.Geometry.get_active_representation(obj)
        if active_representation:
            return active_representation.ContextOfItems
        return ifcopenshell.util.representation.get_context(tool.Ifc.get(), "Model", "Body", "MODEL_VIEW")

    @classmethod
    def get_subcontext_parameters(
        cls, subcontext: ifcopenshell.entity_instance
    ) -> tuple[Union[str, None], Union[str, None], Union[str, None]]:
        return (
            subcontext.ContextType,
            subcontext.ContextIdentifier,
            getattr(subcontext, "TargetView", None),
        )

    @classmethod
    def get_representations_iter(cls, element: ifcopenshell.entity_instance) -> Iterator[ifcopenshell.entity_instance]:
        return ifcopenshell.util.representation.get_representations_iter(element)

    @classmethod
    def get_representation_by_context(
        cls, element: ifcopenshell.entity_instance, context: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        return ifcopenshell.util.representation.get_representation(element, context)

    @classmethod
    def get_cartesian_point_offset(cls, obj: bpy.types.Object) -> npt.NDArray[np.float64] | None:
        props = tool.Blender.get_object_bim_props(obj)
        if props.blender_offset_type == "CARTESIAN_POINT" and props.cartesian_point_offset:
            return np.array(tuple(map(float, props.cartesian_point_offset.split(","))))

    @classmethod
    def get_true_matrix_world(cls, obj: bpy.types.Object) -> npt.NDArray[np.float64]:
        """Blender world matrix of the object's IFC placement.

        A mesh with a cartesian point offset stores its vertices relative to that offset, so
        ``obj.matrix_world`` is the placement translated along its own axes by the offset.
        """
        matrix = np.array(obj.matrix_world, dtype=np.float64)
        if (offset := cls.get_cartesian_point_offset(obj)) is not None:
            matrix[:3, 3] -= matrix[:3, :3] @ offset
        return matrix

    @classmethod
    def record_item_offset(cls, obj: bpy.types.Object, offset: npt.NDArray[np.float64]) -> None:
        """Record on an item object and its mesh that the mesh is stored relative to ``offset``."""
        tool.Loader.record_cartesian_point_offset(obj.data, offset)
        oprops = tool.Blender.get_object_bim_props(obj)
        oprops.blender_offset_type = "CARTESIAN_POINT" if offset.any() else "NONE"
        oprops.cartesian_point_offset = obj.data.get("cartesian_point_offset", "")

    @classmethod
    def get_element_type(cls, element: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
        return ifcopenshell.util.element.get_type(element)

    @classmethod
    def get_elements_of_type(cls, type: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
        return ifcopenshell.util.element.get_types(type)

    @classmethod
    def get_ifc_representation_class(
        cls, element: ifcopenshell.entity_instance, representation: ifcopenshell.entity_instance
    ) -> Union[str, None]:
        if element.is_a("IfcAnnotation"):
            if element.ObjectType == "TEXT":
                return "IfcTextLiteral"
            elif element.ObjectType == "TEXT_LEADER":
                return "IfcGeometricCurveSet/IfcTextLiteral"

        material = ifcopenshell.util.element.get_material(element)
        if material and material.is_a("IfcMaterialProfileSetUsage"):
            return "IfcExtrudedAreaSolid/IfcMaterialProfileSetUsage"

        extruded_areas = [e for e in tool.Ifc.get().traverse(representation) if e.is_a() == "IfcExtrudedAreaSolid"]

        if len(extruded_areas) != 1:
            return  # It's too complex for us to derive topologically right now

        profile_def = extruded_areas[0].SweptArea

        if profile_def.is_a() == "IfcRectangleProfileDef":
            return "IfcExtrudedAreaSolid/IfcRectangleProfileDef"
        elif profile_def.is_a() == "IfcCircleProfileDef":
            return "IfcExtrudedAreaSolid/IfcCircleProfileDef"
        return "IfcExtrudedAreaSolid/IfcArbitraryProfileDefWithVoids"

    @classmethod
    def get_material_checksum(cls, obj: bpy.types.Object) -> str:
        return str([s.id() for s in cls.get_styles(obj) if s])

    @classmethod
    def get_mesh_checksum(cls, mesh: Union[bpy.types.Mesh, bpy.types.Curve]) -> str:
        data_bytes = b""
        if isinstance(mesh, bpy.types.Mesh):
            vertices = mesh.vertices[:]
            edges = mesh.edges[:]
            faces = mesh.polygons[:]

            # Convert mesh data to bytes
            for v in vertices:
                data_bytes += struct.pack("3f", *v.co)
            for e in edges:
                data_bytes += struct.pack("2i", *e.vertices)
            for f in faces:
                data_bytes += struct.pack("%di" % len(f.vertices), *f.vertices)
        elif isinstance(mesh, bpy.types.Curve):
            splines = mesh.splines[:]

            for spline in splines:
                if spline.type == "BEZIER":
                    for bezier_point in spline.bezier_points:
                        data_bytes += struct.pack("3f", *bezier_point.co)
                        data_bytes += struct.pack("3f", *bezier_point.handle_left)
                        data_bytes += struct.pack("3f", *bezier_point.handle_right)
                else:
                    for point in spline.points:
                        data_bytes += struct.pack("4f", *point.co)

        hasher = hashlib.sha1()
        hasher.update(data_bytes)
        return hasher.hexdigest()

    @classmethod
    def get_object_data(cls, obj: bpy.types.Object) -> Union[bpy.types.ID, None]:
        return obj.data

    @classmethod
    def get_object_materials_without_styles(cls, obj: bpy.types.Object) -> list[bpy.types.Material]:
        return [
            s.material for s in obj.material_slots if s.material and not tool.Blender.get_ifc_definition_id(s.material)
        ]

    @classmethod
    def get_profile_set_usage(cls, element: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
        material = ifcopenshell.util.element.get_material(element)
        if material:
            if material.is_a("IfcMaterialProfileSetUsage"):
                return material

    @classmethod
    def get_representation_data(cls, representation: ifcopenshell.entity_instance) -> Union[bpy.types.Mesh, None]:
        return bpy.data.meshes.get((cls.get_representation_name(representation), None))

    @classmethod
    def get_representation_id(cls, representation: ifcopenshell.entity_instance) -> int:
        return representation.id()

    @classmethod
    def get_representation_name(cls, representation: ifcopenshell.entity_instance) -> str:
        return tool.Loader.get_mesh_name(representation)

    @classmethod
    def get_styles(
        cls, obj: bpy.types.Object, only_assigned_to_faces: bool = False
    ) -> list[Union[ifcopenshell.entity_instance, None]]:
        styles = [tool.Ifc.get_entity(s.material) for s in obj.material_slots if s.material]
        if not only_assigned_to_faces:
            return styles

        usage_count = [0] * len(obj.material_slots)
        if not usage_count:  # if there are no materials, polygons will still use index 0
            return []

        for poly in obj.data.polygons:
            usage_count[poly.material_index] += 1

        # remove usages for empty material slots
        for i, slot in reversed(list(enumerate(obj.material_slots))):
            if not slot.material:
                del usage_count[i]

        styles = [style for style, usage in zip(styles, usage_count, strict=True) if usage > 0]
        return styles

    # TODO: multiple Literals?
    @classmethod
    def get_text_literal(
        cls, representation: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        texts = [i for i in representation.Items if i.is_a("IfcTextLiteral")]
        if texts:
            return texts[0]

    @classmethod
    def get_total_representation_items(cls, obj: bpy.types.Object) -> int:
        return max(1, len(obj.material_slots))

    @classmethod
    def has_data_users(cls, data: bpy.types.ID) -> bool:
        return data.users != 0

    @classmethod
    def is_geometric_data(cls, data: Union[bpy.types.ID, None]) -> TypeGuard[Union[bpy.types.Mesh, bpy.types.Curve]]:
        if not data:
            return False
        if isinstance(data, bpy.types.Mesh):
            return bool(data.vertices)
        elif isinstance(data, bpy.types.Curve):
            return bool(data.splines)
        return False

    @classmethod
    def has_material_style_override(cls, element: ifcopenshell.entity_instance) -> bool:
        if element.is_a("IfcTypeProduct"):
            return False
        own_material = ifcopenshell.util.element.get_material(element, should_inherit=False)
        if own_material:
            # Material usages just inherit the style from the type material, so can't override it.
            if own_material.is_a("IfcMaterialUsageDefinition"):
                return False
            own_material = ifcopenshell.util.element.get_materials(element, should_inherit=False)[0]
            inherited_style = cls.get_inherited_material_style(element)
            style = tool.Material.get_style(own_material) if own_material else None
            if inherited_style != style:
                return True
        return False

    @classmethod
    def reimport_element_representations(
        cls, obj: bpy.types.Object, representation: ifcopenshell.entity_instance, apply_openings: bool = True
    ) -> None:
        element = tool.Ifc.get_entity(obj)
        assert element

        ifc_file = tool.Ifc.get()
        elements: set[ifcopenshell.entity_instance] = set()
        element_types: set[ifcopenshell.entity_instance] = set()
        representation = ifcopenshell.util.representation.resolve_representation(representation)
        context = representation.ContextOfItems
        for mapped_element in ifcopenshell.util.element.get_elements_by_representation(tool.Ifc.get(), representation):
            if mapped_element.is_a("IfcTypeProduct"):
                element_types.add(mapped_element)
            else:
                elements.add(mapped_element)
                if element_type := ifcopenshell.util.element.get_type(mapped_element):
                    element_types.add(element_type)

        def change_data(obj: bpy.types.Object, element: ifcopenshell.entity_instance, data: bpy.types.ID) -> None:
            old_data = obj.data
            if type(old_data) == type(data):
                cls.change_object_data(obj, data, is_global=False)
            else:
                obj = cls.recreate_object_with_data(obj, data, is_global=False)
            cls.record_object_materials(obj)
            # old_data is None when the object had no mesh (e.g. an EMPTY being given geometry);
            # recreate_object_with_data already handled that transition above, so there is nothing to
            # clean up. Guard has_data_users/delete_data, which both assume a non-None datablock.
            if old_data is not None and not cls.has_data_users(old_data):
                cls.delete_data(old_data)
            cls.clear_modifiers(obj)

        # Import swept disk solids as Blender curves if possible.
        elements_without_openings = {e for e in elements if not getattr(e, "HasOpenings", False)}
        curve, curve_thickness = None, None
        for element_ in elements_without_openings | element_types:
            if not tool.Loader.is_native_swept_disk_solid(element, representation):
                continue
            if curve is None:
                mesh_name = tool.Loader.get_mesh_name(representation)
                native_data = {
                    "representation": representation,
                    # TODO: calculate mapped item matrix.
                    "matrix": np.eye(4),
                }
                curve, curve_thickness = tool.Loader.create_native_swept_disk_solid(element, mesh_name, native_data)
                tool.Ifc.link(representation, curve)
            obj = tool.Ifc.get_object(element)
            change_data(obj, element, curve)
            tool.Loader.setup_native_swept_disk_solid_thickness(obj, curve_thickness)
            elements.discard(element_)
            element_types.discard(element_)

        if not elements and not element_types:
            return

        # Fallback to custom methods as IOS doesn't process points, see #5218.
        representation_type = representation.RepresentationType
        if representation_type in ("PointCloud", "Point", "Vertex"):
            if representation_type == "Vertex":
                mesh = tool.Loader.create_structural_point_connection_mesh(representation)
            else:
                mesh = tool.Loader.create_point_cloud_mesh(representation)

            if mesh is None:
                raise Exception(f"Failed to process representation with custom method: {representation}.")

            tool.Ifc.link(representation, mesh)
            for element in elements | element_types:
                obj = tool.Ifc.get_object(element)
                change_data(obj, element, mesh)
            return

        logger = logging.getLogger("ImportIFC")
        ifc_import_settings = bonsai.bim.import_ifc.IfcImportSettings.factory(bpy.context, None, logger)
        settings = ifcopenshell.geom.settings()
        settings.set("weld-vertices", True)
        settings.set("apply-default-materials", False)
        settings.set("layerset-first", True)
        settings.set("keep-bounding-boxes", True)
        settings.set("dimensionality", ifcopenshell.ifcopenshell_wrapper.CURVES_SURFACES_AND_SOLIDS)
        settings.set("mesher-linear-deflection", ifc_import_settings.deflection_tolerance)
        settings.set("mesher-angular-deflection", ifc_import_settings.angular_tolerance)
        geometry_library = ifc_import_settings.geometry_library

        ifc_importer = bonsai.bim.import_ifc.IfcImporter(ifc_import_settings)
        ifc_importer.file = tool.Ifc.get()

        settings.set("context-ids", [context.id()])
        if not apply_openings:
            settings.set("disable-opening-subtractions", True)

        shape = None
        if elements:
            iterator = ifcopenshell.geom.iterator(
                settings,
                tool.Ifc.get(),
                multiprocessing.cpu_count(),
                include=elements,
                geometry_library=geometry_library,
            )
        else:
            iterator = None  # For example, when switching representation of a type with no occurrences
        meshes = {}
        base_representation = representation
        if iterator and iterator.initialize():
            while True:
                shape = iterator.get()
                assert isinstance(shape, W.triangulation_element)
                element = tool.Ifc.get().by_id(shape.id)
                if obj := tool.Ifc.get_object(element):
                    # It's possible that there will be multiple shapes for the same context,
                    # Unfortunately, iterator still processes them all and
                    # we need to ensure we pick the one that was requested for reimport.
                    representation_id = tool.Loader.get_representation_id_from_shape(shape.geometry)
                    representation = ifc_file.by_id(representation_id)
                    resolved_representation = ifcopenshell.util.representation.resolve_representation(representation)
                    if resolved_representation != base_representation:
                        if not iterator.next():
                            break
                        continue

                    mesh_name = tool.Loader.get_mesh_name_from_shape(shape.geometry)
                    mesh = meshes.get(mesh_name)
                    if mesh is None:
                        if element.is_a("IfcAnnotation") and element.ObjectType == "DRAWING":
                            mesh = tool.Loader.create_camera(element, representation, shape)
                        elif element.is_a("IfcAnnotation") and ifc_importer.is_curve_annotation(element):
                            mesh = ifc_importer.create_curve(element, shape)
                        elif shape:
                            cartesian_point_offset = cls.get_cartesian_point_offset(obj)
                            if cartesian_point_offset is None:
                                cartesian_point_offset = False
                            mesh = ifc_importer.create_mesh(
                                element, shape, cartesian_point_offset=cartesian_point_offset
                            )
                            ifc_importer.material_creator.load_existing_materials()
                            shape_has_openings = cls.does_shape_has_openings(shape)
                            ifc_importer.material_creator.create(element, obj, mesh, shape_has_openings)
                            mprops = tool.Geometry.get_mesh_props(mesh)
                            mprops.has_openings_applied = apply_openings
                            if not shape_has_openings:
                                tool.Loader.load_indexed_colour_map(representation, mesh)
                        tool.Loader.link_mesh(shape, mesh)
                        meshes[mesh_name] = mesh

                    change_data(obj, element, mesh)

                if not iterator.next():
                    break

        for element in element_types:
            if obj := tool.Ifc.get_object(element):
                # A type may hold several representations in one context (e.g. a 'Body' body
                # plus a 'Reference' opening template), and get_representation() matches only
                # by context. When base_representation is one of this type's own
                # representations - i.e. we are reimporting it directly, such as switching to
                # the Reference rep - render exactly that, otherwise the context lookup could
                # return the wrong one. But element_types also contains each occurrence's
                # type (see above), for which base_representation is not theirs; fall back to
                # the context lookup there (and skip, as before, when it has none).
                type_representations = [
                    ifcopenshell.util.representation.resolve_representation(rm.MappedRepresentation)
                    for rm in (element.RepresentationMaps or [])
                ]
                if base_representation in type_representations:
                    representation = base_representation
                else:
                    representation = ifcopenshell.util.representation.get_representation(element, context)
                if representation:
                    geometry = ifcopenshell.geom.create_shape(
                        settings, representation, geometry_library=geometry_library
                    )
                    mesh_name = tool.Loader.get_mesh_name_from_shape(geometry)
                    mesh = meshes.get(mesh_name)
                    if mesh is None:
                        # Duplicate code
                        representation = tool.Ifc.get().by_id(int(geometry.id.split("-")[0]))
                        if geometry:
                            mesh = ifc_importer.create_mesh(element, geometry)
                            tool.Loader.link_mesh(geometry, mesh)
                            ifc_importer.material_creator.load_existing_materials()
                            shape_has_openings = False
                            ifc_importer.material_creator.create(element, obj, mesh, shape_has_openings)
                            mprops = tool.Geometry.get_mesh_props(mesh)
                            mprops.has_openings_applied = apply_openings
                            if not shape_has_openings:
                                tool.Loader.load_indexed_colour_map(representation, mesh)
                        meshes[mesh_name] = mesh

                    change_data(obj, element, mesh)

    @classmethod
    def does_shape_has_openings(
        cls, shape: Union[ifcopenshell.geom.ShapeElementType, ifcopenshell.geom.ShapeType]
    ) -> bool:
        return "openings" in getattr(shape, "geometry", shape).id

    @classmethod
    def import_representation_parameters(cls, data: bpy.types.Mesh) -> None:
        props = tool.Geometry.get_mesh_props(data)
        elements = tool.Ifc.get().traverse(tool.Ifc.get().by_id(props.ifc_definition_id))
        props.ifc_parameters.clear()
        for element in elements:
            if element.is_a("IfcRepresentationItem") or element.is_a("IfcParameterizedProfileDef"):
                for i in range(0, len(element)):
                    if element.attribute_type(i) == "DOUBLE":
                        new = props.ifc_parameters.add()
                        new.name = "{}/{}".format(element.is_a(), element.attribute_name(i))
                        new.step_id = element.id()
                        new.type = element.attribute_type(i)
                        new.index = i
                        if element[i]:
                            new.value = element[i]

    @classmethod
    def is_body_representation(cls, representation: ifcopenshell.entity_instance) -> bool:
        return representation.ContextOfItems.ContextIdentifier == "Body"

    @classmethod
    def is_box_representation(cls, representation: ifcopenshell.entity_instance) -> bool:
        return representation.ContextOfItems.ContextIdentifier == "Box"

    @classmethod
    def is_data_supported_for_adding_representation(
        cls, data: Union[bpy.types.ID, None]
    ) -> TypeIs[
        Union[
            bpy.types.Mesh,
            bpy.types.Curve,
            bpy.types.Camera,
        ]
    ]:
        supported_types = (
            bpy.types.Mesh,
            bpy.types.Curve,
            bpy.types.Camera,
        )
        if not data:
            return False
        return isinstance(data, supported_types)

    TYPES_WITH_MESH_PROPERTIES = Union[
        bpy.types.Mesh,
        bpy.types.Curve,
        bpy.types.Camera,
        bpy.types.PointLight,
    ]

    @classmethod
    def has_mesh_properties(
        cls, data: Union[bpy.types.ID, None], supported_types=get_args(TYPES_WITH_MESH_PROPERTIES)
    ) -> TypeIs[TYPES_WITH_MESH_PROPERTIES]:
        if not data:
            return False
        return isinstance(data, supported_types)

    @classmethod
    def is_scaled(cls, obj: bpy.types.Object) -> bool:
        return not all([tool.Cad.is_x(o, 1.0) for o in obj.scale])

    @classmethod
    def is_mapped_representation(cls, representation: ifcopenshell.entity_instance) -> bool:
        return representation.RepresentationType == "MappedRepresentation"

    @classmethod
    def is_meshlike(cls, representation: ifcopenshell.entity_instance) -> bool:
        if ifcopenshell.util.representation.resolve_representation(representation).RepresentationType in (
            "AdvancedBrep",
            "Annotation2D",
            "Annotation3D",
            "BoundingBox",
            "Brep",
            "Curve",
            "Curve2D",
            "Curve3D",
            "FillArea",
            "GeometricCurveSet",
            "GeometricSet",
            "Point",
            "PointCloud",
            "Surface",
            "Surface2D",
            "Surface3D",
            "SurfaceModel",
            "Tessellation",
        ):
            return True
        return False

    @classmethod
    def is_meshlike_item(cls, item: ifcopenshell.entity_instance) -> bool:
        return (
            item.is_a("IfcTessellatedItem")
            or item.is_a("IfcManifoldSolidBrep")
            or item.is_a("IfcVertex")
            or item.is_a("IfcEdge")
            or item.is_a("IfcFace")
        )

    @classmethod
    def is_curvelike_item(cls, item: ifcopenshell.entity_instance) -> bool:
        return (
            item.is_a("IfcPolyline")
            or item.is_a("IfcCompositeCurve")
            or item.is_a("IfcIndexedPolyCurve")
            or item.is_a("IfcCircle")
        )

    @classmethod
    def is_movable(cls, item: ifcopenshell.entity_instance) -> bool:
        return item.is_a("IfcSweptAreaSolid") or item.is_a("IfcHalfSpaceSolid")

    @classmethod
    def is_profile_based(cls, data: TYPES_WITH_MESH_PROPERTIES) -> bool:
        props = tool.Geometry.get_mesh_props(data)
        return props.subshape_type == "PROFILE"

    @classmethod
    def is_profile_object_active(cls) -> bool:
        obj = bpy.context.active_object
        return bool(obj and (data := obj.data) and isinstance(data, bpy.types.Mesh) and cls.is_profile_based(data))

    @classmethod
    def is_swept_profile(cls, representation: ifcopenshell.entity_instance) -> bool:
        return ifcopenshell.util.representation.resolve_representation(representation).RepresentationType in (
            "SweptSolid",
        )

    @classmethod
    def get_representation_item(cls, obj: bpy.types.Object) -> Union[ifcopenshell.entity_instance, None]:
        data = obj.data
        if not isinstance(data, Geometry.TYPES_WITH_MESH_PROPERTIES):
            return None
        ifc_id = tool.Geometry.get_mesh_props(data).ifc_definition_id
        if not ifc_id:
            return None
        try:
            item = tool.Ifc.get().by_id(ifc_id)
        except RuntimeError:
            return None
        if item.is_a("IfcRepresentationItem"):
            return item
        return None

    @classmethod
    def is_representation_item(cls, obj: bpy.types.Object) -> bool:
        return bool(cls.get_representation_item(obj))

    @classmethod
    def get_active_or_representation_obj(cls) -> bpy.types.Object | None:
        if obj := tool.Blender.get_active_object():
            if tool.Ifc.get_entity(obj):
                return obj
            elif tool.Geometry.is_representation_item(obj):
                return tool.Geometry.get_geometry_props().representation_obj

    @classmethod
    def is_boolean_operand(cls, obj: bpy.types.Object) -> bool:
        return bool(
            (data := obj.data)
            and isinstance(data, Geometry.TYPES_WITH_MESH_PROPERTIES)
            and (ifc_id := tool.Geometry.get_mesh_props(data).ifc_definition_id)
            and (item := tool.Ifc.get().by_id(ifc_id))
            and (
                item.is_a("IfcBooleanResult")
                or item.is_a("IfcCsgPrimitive3D")
                or item.is_a("IfcHalfSpaceSolid")
                or item.is_a("IfcSolidModel")
                or item.is_a("IfcTessellatedFaceSet")
            )
        )

    @classmethod
    def is_text_literal(cls, representation: ifcopenshell.entity_instance) -> bool:
        items = ifcopenshell.util.representation.resolve_items(representation)
        return bool([i for i in items if i["item"].is_a("IfcTextLiteral")])

    @classmethod
    def is_type_product(cls, element: ifcopenshell.entity_instance) -> bool:
        return element.is_a("IfcTypeProduct")

    @classmethod
    def link(cls, element: ifcopenshell.entity_instance, obj: bpy.types.Mesh) -> None:
        tool.Ifc.link(element, obj)

    @classmethod
    def record_object_materials(cls, obj: bpy.types.Object) -> None:
        props = tool.Geometry.get_mesh_props(obj.data)
        props.material_checksum = cls.get_material_checksum(obj)

    @classmethod
    def record_object_position(cls, obj: bpy.types.Object) -> None:
        # These are recorded separately because they have different numerical tolerances
        props = tool.Blender.get_object_bim_props(obj)
        props.location_checksum = repr(tool.Blender.np_array_legacy(obj.matrix_world.translation).tobytes())
        props.rotation_checksum = repr(tool.Blender.np_array_legacy(obj.matrix_world.to_3x3()).tobytes())

    @classmethod
    def commit_placement_if_moved(cls, obj: bpy.types.Object, *, apply_scale: bool = True) -> None:
        """Write ``obj.matrix_world`` back to its IFC ``ObjectPlacement`` when the
        object has drifted since its last placement commit.

        Scope: drop-in only when the gate is exactly ``is_moved(obj)``. Call sites
        whose gate is wider (e.g. ``is_moved OR is_scaled``) or already enforced
        upstream (inside an ``if is_moved:`` block) should call
        ``edit_object_placement`` directly to avoid the redundant inner check."""
        if not tool.Ifc.is_moved(obj):
            return
        bonsai.core.geometry.edit_object_placement(
            tool.Ifc, tool.Geometry, tool.Surveyor, obj=obj, apply_scale=apply_scale
        )

    @classmethod
    def restore_placement_from_ifc(cls, obj: bpy.types.Object, element: ifcopenshell.entity_instance) -> None:
        """Snap ``obj.matrix_world`` back to ``element``'s committed IFC placement,
        then re-baseline the drift checksum so ``tool.Ifc.is_moved(obj)`` returns
        False afterwards.

        Precondition: ``element.ObjectPlacement`` must not be None. Callers in a
        cancel-style flow that want a "restore-or-clear-drift" semantic must gate
        on ObjectPlacement themselves and call ``record_object_position`` directly
        in the no-placement branch."""
        assert element.ObjectPlacement is not None, (
            "restore_placement_from_ifc requires ObjectPlacement — gate the caller "
            "or use restore_or_rebaseline_placement for the restore-or-clear-drift semantic"
        )
        matrix_np = ifcopenshell.util.placement.get_placement(element.ObjectPlacement, should_return_si=True)
        obj.matrix_world = tool.Loader.apply_blender_offset_to_matrix_world(obj, matrix_np)
        cls.record_object_position(obj)

    @classmethod
    def restore_or_rebaseline_placement(cls, obj: bpy.types.Object, element: ifcopenshell.entity_instance) -> None:
        """Cancel-flow placement restore: revert ``obj.matrix_world`` to the committed
        IFC placement; when the element has no ObjectPlacement, re-baseline the drift
        checksum instead so a subsequent edit does not silently commit the discarded drag."""
        if not tool.Ifc.is_moved(obj):
            return
        if element.ObjectPlacement is None:
            cls.record_object_position(obj)
            return
        cls.restore_placement_from_ifc(obj, element)

    @classmethod
    def remove_connection(cls, connection: ifcopenshell.entity_instance) -> None:
        tool.Ifc.get().remove(connection)

    @classmethod
    def rename_object(cls, obj: bpy.types.Object, name: str) -> None:
        obj.name = name

    @classmethod
    def recreate_object_with_data(
        cls, obj: bpy.types.Object, data: Union[bpy.types.ID, None], is_global: bool = False
    ) -> bpy.types.Object:
        """Recreate a Blender object with the provided `data`.

        This method is useful when an object should no longer have associated
        data (in Blender, you cannot simply assign .data to None).
        Or if object is an empty and should now have a data.

        The object's original data is not handled by this method and should be
        processed separately to avoid leaving orphan data.

        Original `obj` is deleted and becomes invalid and should be replaced
        with an object returned by this method.

        :param is_global: Whether all `obj` occurrences should also be recreated
        with the provided `data`. Works only if `obj` is an IfcTypeProduct.
        :return: The newly recreated object.
        """
        element = tool.Ifc.get_entity(obj)
        name = obj.name
        if element:
            if is_global and element.is_a("IfcTypeProduct"):
                ocurrences = ifcopenshell.util.element.get_types(element)
                for occurrence in ocurrences:
                    obj_ = tool.Ifc.get_object(occurrence)
                    assert isinstance(obj_, bpy.types.Object)
                    cls.recreate_object_with_data(obj_, data)

            tool.Ifc.unlink(element=element)

        obj.name = ifcopenshell.guid.new()
        new_obj = bpy.data.objects.new(name, data)

        if element:
            tool.Ifc.link(element, new_obj)
        for collection in obj.users_collection:
            collection.objects.link(new_obj)
        new_obj.matrix_world = obj.matrix_world
        bpy.data.objects.remove(obj)
        # Resync the view layer, or iterating view_layer.objects can yield None for the removed object.
        bpy.context.view_layer.update()
        return new_obj

    @classmethod
    def detach_representation(cls, product: ifcopenshell.entity_instance) -> None:
        """Replace ``product.Representation`` with a deep copy so the product
        no longer shares its representation tree (mapped or direct) with any
        other entity. The ``IfcGeometricRepresentationContext`` is excluded
        from the copy so contexts stay file-singletons. No-op when the
        product has no ``Representation`` attribute or it is unset."""
        rep = getattr(product, "Representation", None)
        if rep is None:
            return
        product.Representation = ifcopenshell.util.element.copy_deep(
            tool.Ifc.get(), rep, exclude=["IfcGeometricRepresentationContext"]
        )

    @classmethod
    def resolve_mapped_representation(
        cls, representation: ifcopenshell.entity_instance
    ) -> ifcopenshell.entity_instance:
        if representation.RepresentationType == "MappedRepresentation":
            if not representation.Items:
                return representation
            return cls.resolve_mapped_representation(representation.Items[0].MappingSource.MappedRepresentation)
        return representation

    @classmethod
    def unresolve_type_representation(
        cls, representation: ifcopenshell.entity_instance, occurence: ifcopenshell.entity_instance
    ) -> ifcopenshell.entity_instance:
        if not ifcopenshell.util.element.get_type(occurence):
            return representation

        if representation.RepresentationType == "MappedRepresentation":
            return representation

        context = representation.ContextOfItems
        for mapped_representation in occurence.Representation.Representations:
            if mapped_representation.ContextOfItems != context:
                continue
            if cls.resolve_mapped_representation(mapped_representation) == representation:
                return mapped_representation

        raise Exception(
            f"Couldn't find any representation matching type representation {representation} in occurrence {occurence}."
        )

    @classmethod
    def run_geometry_update_representation(cls, obj: bpy.types.Object) -> None:
        bpy.ops.bim.update_representation(obj=obj.name, ifc_representation_class="")

    @classmethod
    def run_style_add_style(cls, obj: bpy.types.Material) -> ifcopenshell.entity_instance:
        return bonsai.core.style.add_style(tool.Ifc, tool.Style, obj=obj)

    @classmethod
    def select_connection(cls, connection: ifcopenshell.entity_instance) -> None:
        obj = tool.Ifc.get_object(connection.RelatingElement)
        if obj:
            obj.select_set(True)
        obj = tool.Ifc.get_object(connection.RelatedElement)
        if obj:
            obj.select_set(True)

    @classmethod
    def should_force_faceted_brep(cls) -> bool:
        props = tool.Geometry.get_geometry_props()
        return props.should_force_faceted_brep

    @classmethod
    def should_force_triangulation(cls) -> bool:
        props = tool.Geometry.get_geometry_props()
        return props.should_force_triangulation

    @classmethod
    def should_generate_uvs(cls, obj: bpy.types.Object) -> bool:
        if tool.Ifc.get().schema == "IFC2X3":
            return False
        for slot in obj.material_slots:
            if slot.material and tool.Style.get_use_nodes(slot.material):
                for node in slot.material.node_tree.nodes:
                    if node.type == "TEX_COORD" and node.outputs["UV"].links:
                        return True
                    elif node.type == "UVMAP" and node.outputs["UV"].links and node.uv_map:
                        return True
        return False

    @classmethod
    def should_use_presentation_style_assignment(cls) -> bool:
        props = tool.Geometry.get_geometry_props()
        return props.should_use_presentation_style_assignment

    @classmethod
    def get_model_representations(cls) -> list[ifcopenshell.entity_instance]:
        return tool.Ifc.get().by_type("IfcShapeRepresentation")

    @classmethod
    def flip_object(cls, obj: bpy.types.Object, flip_local_axes: str) -> None:
        assert len(flip_local_axes) == 2, "flip_local_axes must be two axes to flip"
        rotation_axis = next(i for i in "XYZ" if i not in flip_local_axes)
        rotation_axis_i = "XYZ".index(rotation_axis)

        bb_data = tool.Blender.get_object_bounding_box(obj)
        # min max points of rotated plane of origin based bounding box
        min_point = Vector([min(i, 0) for i in bb_data["min_point"]])
        max_point = Vector([max(i, 0) for i in bb_data["max_point"]])
        # keep it in rotated plane only
        max_point[rotation_axis_i] = min_point[rotation_axis_i]

        # to compensate for flipped two axes
        # we adjust new max point to match previous min point (or vice versa)
        original_min_point = obj.matrix_world @ min_point
        obj.matrix_world = obj.matrix_world @ Matrix.Rotation(pi, 4, rotation_axis)
        new_max_point = obj.matrix_world @ max_point
        obj.matrix_world.translation += original_min_point - new_max_point

        bpy.context.view_layer.update()

    @classmethod
    def enable_editing_representation_items(cls, obj: bpy.types.Object) -> None:
        element_id = tool.Ifc.get_entity(obj).id()
        tool.Ifc.subscribe(
            ("representation_items", element_id),
            (
                "IfcRepresentationItem",
                "IfcRepresentation",
                "IfcRepresentationMap",
                "IfcProductRepresentation",
                "IfcShapeAspect",
                "IfcPresentationItem",
                "IfcPresentationStyle",
                "IfcPresentationLayerAssignment",
            ),
            lambda: cls.refresh_representation_items(element_id),
        )
        props = cls.get_object_geometry_props(obj)
        props.is_editing = True
        # Rows are re-sorted below, so keep the active row on the same item rather than the same index
        active_item_id = active_item.ifc_definition_id if (active_item := props.active_item) else None
        props.items.clear()

        def add_tag(item, tag: str) -> None:
            if item.tags:
                item.tags += ","
            item.tags += tag

        if tool.Geometry.has_mesh_properties(data := obj.data):
            representation = tool.Geometry.get_data_representation(data)
            assert representation

            # Shape aspects must be considered from the PartOfProductDefinitionShape level
            element = tool.Ifc.get_entity(obj)
            assert element
            constituent_materials = {}
            if constituent_set := cls.get_material_constituent_set(element):
                constituent_materials = {c.Name: c.Material for c in constituent_set.MaterialConstituents or ()}
            constituent_names = set(constituent_materials)
            # A single material is what every item is made of, and styles those without a style of their own
            single_material_style = None
            if single_material := cls.get_element_single_material(element):
                single_material_style = tool.Material.get_style(single_material)
            product_reps = []
            if element.is_a("IfcProduct"):
                product_reps = [element.Representation]
                if element_type := ifcopenshell.util.element.get_type(element):
                    product_reps.extend(element_type.RepresentationMaps or [])
            elif element.is_a("IfcTypeProduct"):
                product_reps = element.RepresentationMaps
            item_aspect = {}
            for product_rep in product_reps:
                for aspect in getattr(product_rep, "HasShapeAspects", ()):
                    for aspect_rep in aspect.ShapeRepresentations:
                        if aspect_rep.ContextOfItems != representation.ContextOfItems:
                            continue
                        for item in aspect_rep.Items:
                            item_aspect[item] = aspect

            # IfcShapeRepresentation or IfcTopologyRepresentation.
            if not representation.is_a("IfcShapeModel"):
                return
            queue = list(representation.Items)
            while queue:
                item = queue.pop()
                if item.is_a("IfcMappedItem"):
                    queue.extend(item.MappingSource.MappedRepresentation.Items)
                else:
                    new = props.items.add()
                    new.name = item.is_a()
                    new.ifc_definition_id = item.id()

                    styles = []
                    for inverse in tool.Ifc.get().get_inverse(item):
                        if inverse.is_a("IfcStyledItem"):
                            styles = inverse.Styles
                            if styles and styles[0].is_a("IfcPresentationStyleAssignment"):
                                styles = styles[0].Styles
                            for style in styles:
                                if style.is_a("IfcSurfaceStyle"):
                                    new.surface_style = style.Name or "Unnamed"
                                    new.surface_style_id = style.id()
                        elif inverse.is_a("IfcPresentationLayerAssignment"):
                            new.layer = inverse.Name or "Unnamed"
                            new.layer_id = inverse.id()
                        elif inverse.is_a("IfcIndexedTextureMap"):
                            add_tag(new, "UV")
                        elif inverse.is_a("IfcIndexedColourMap"):
                            add_tag(new, "Colour")

                    if aspect := item_aspect.get(item, None):
                        new.shape_aspect = aspect.Name
                        new.shape_aspect_id = aspect.id()
                        # Its style is a copy of its material constituent's (see apply_shape_aspect_style)
                        new.is_style_from_material = bool(new.surface_style) and aspect.Name in constituent_names
                    if new.shape_aspect in constituent_materials:
                        material = constituent_materials[new.shape_aspect]
                        new.material = (material.Name or "Unnamed") if material else ""
                    elif single_material and not new.shape_aspect:
                        new.material = single_material.Name or "Unnamed"
                        new.is_material_from_element = True
                    if single_material_style and not new.surface_style:
                        new.surface_style = single_material_style.Name or "Unnamed"
                        new.surface_style_id = single_material_style.id()
                        new.is_style_from_material = True

            # sort created items
            sorted_items = sorted(props.items[:], key=lambda i: (not i.shape_aspect, i.shape_aspect))
            for i, item in enumerate(sorted_items[:-1]):  # last item is sorted automatically
                props.items.move(props.items[:].index(item), i)

            if active_item_id is not None:
                for i, item in enumerate(props.items):
                    if item.ifc_definition_id == active_item_id:
                        # The raw value, so the update callback doesn't select the item
                        props["active_item_index"] = i
                        break

    @classmethod
    def refresh_representation_items(cls, element_id: int) -> bool:
        """Rebuild the items list of this element's object; False once it no longer has one open."""
        try:
            element = tool.Ifc.get().by_id(element_id)
        except RuntimeError:
            return False
        obj = tool.Ifc.get_object(element)
        if not (obj and cls.get_object_geometry_props(obj).is_editing):
            return False
        if not cls.get_data_representation(obj.data):
            cls.disable_editing_representation_items(obj)
            return False
        cls.enable_editing_representation_items(obj)
        return True

    @classmethod
    def disable_editing_representation_items(cls, obj: bpy.types.Object) -> None:
        tool.Ifc.unsubscribe(("representation_items", tool.Ifc.get_entity(obj).id()))
        cls.get_object_geometry_props(obj).is_editing = False

    @classmethod
    def reload_representation(cls, obj_or_objs: Union[bpy.types.Object, Iterable[bpy.types.Object]]) -> None:
        """Reload object/objects active representation.

        Ensures that same representations won't be reloaded multiple times.
        """
        objs = obj_or_objs if isinstance(obj_or_objs, Iterable) else [obj_or_objs]
        ifc_file = tool.Ifc.get()

        # Find all objects that use the same representation
        # as there are possibility that some of them have openings
        # (each representation with opening has a unique Mesh)
        # and therefore reloading Mesh of it's type or occurrence
        # might not be enough.
        elements = set()
        for obj in objs:
            representation = tool.Geometry.get_active_representation(obj)
            if not representation:
                continue
            representation = tool.Geometry.resolve_mapped_representation(representation)
            elements.update(ifcopenshell.util.element.get_elements_by_representation(ifc_file, representation))

        # Filter out unique meshes to avoid
        # reloading the same representation multiple times.
        meshes_to_objects: dict[bpy.types.Mesh, bpy.types.Object] = {}
        for element in elements:
            # Some objects may not exist if they are filtered out, or are unloaded (e.g. openings)
            if (obj := tool.Ifc.get_object(element)) and obj.data:
                meshes_to_objects[obj.data] = obj

        for obj in meshes_to_objects.values():
            cls._reload_representation(obj)

    @classmethod
    def _reload_representation(cls, obj: bpy.types.Object) -> None:
        """Reload representation only for this object.

        Be careful as this method won't reload representation for related objects
        that use the same representation but have different meshes
        (e.g. because of the openings).
        In the most cases just use reload_representation
        as it will handle those complications by itself.
        """
        representation = cls.get_active_representation(obj)
        assert representation
        bonsai.core.geometry.switch_representation(
            tool.Ifc,
            tool.Geometry,
            obj=obj,
            representation=representation,
            apply_openings=True,
        )

    @classmethod
    def switch_from_representation(cls, obj: bpy.types.Object, representation: ifcopenshell.entity_instance) -> None:
        """Switch object representation to any other besides `representation`.

        If no other representation present, will replace object with an empty.
        Method assumes that `obj` does have a current representation (it could be not `representation`).

        Will clean up old ``obj.data`` if no other users exist.
        """
        element = tool.Ifc.get_entity(obj)
        assert element

        active_representation = tool.Geometry.get_active_representation(obj)
        active_representation = tool.Geometry.resolve_mapped_representation(active_representation)
        if active_representation != representation:
            return

        new_representation = None
        for r in cls.get_representations_iter(element):
            r = tool.Geometry.resolve_mapped_representation(r)
            if r != representation:
                new_representation = r
                break

        # `representation` is the only representation for object.
        if new_representation is None:
            old_data = obj.data
            assert old_data is not None
            cls.recreate_object_with_data(obj, None)
            if not cls.has_data_users(old_data):
                cls.delete_data(old_data)
            return

        bonsai.core.geometry.switch_representation(
            tool.Ifc,
            tool.Geometry,
            obj=obj,
            representation=new_representation,
        )

    @classmethod
    def remove_representation_item(
        cls, representation_item: ifcopenshell.entity_instance, element: ifcopenshell.entity_instance
    ) -> None:
        """Remove IfcRepresentationItem.

        :param representation_item: item to remove.
        :param element: item's element. Is used to unmark manual booleans.
        """
        # NOTE: a lot of shared code with `geometry.remove_representation`
        ifc_file = tool.Ifc.get()
        shape_aspects: list[ifcopenshell.entity_instance] = []

        consider_inverses = []
        styled_item, colour, texture, layer = None, None, None, None
        [consider_inverses.append(styled_item := t) for t in representation_item.StyledByItem]
        # IFC2X3 is using LayerAssignments
        for t in (
            representation_item.LayerAssignment
            if hasattr(representation_item, "LayerAssignment")
            else representation_item.LayerAssignments
        ):
            consider_inverses.append(layer := t)
        # IfcTessellatedFaceSet
        [consider_inverses.append(colour := t) for t in getattr(representation_item, "HasColours", [])]
        [consider_inverses.append(texture := t) for t in getattr(representation_item, "HasTextures", [])]

        representation = None
        boolean_results_to_remove: set[ifcopenshell.entity_instance] = set()
        for inverse in ifc_file.get_inverse(representation_item):
            if inverse.is_a("IfcShapeRepresentation"):
                if inverse.OfShapeAspect:
                    shape_aspects.append(inverse.OfShapeAspect[0])
                else:
                    representation = inverse
            elif inverse.is_a("IfcBooleanResult"):
                if inverse.SecondOperand == representation_item:
                    other_operand = inverse.FirstOperand
                else:
                    other_operand = inverse.SecondOperand
                for inverse2 in ifc_file.get_inverse(inverse):
                    if inverse2.is_a("IfcBooleanResult"):
                        if inverse2.FirstOperand == inverse:
                            inverse2.FirstOperand = other_operand
                        else:
                            inverse2.SecondOperand = other_operand
                    elif inverse2.is_a("IfcShapeRepresentation"):
                        inverse2.Items = tuple(set(inverse2.Items) - {inverse} | {other_operand})
                boolean_results_to_remove.add(inverse)

        if styled_item:
            consider_inverses.remove(styled_item)
            ifc_file.remove(styled_item)
        if layer and len(layer.AssignedItems) == 1:
            consider_inverses.remove(layer)
            ifc_file.remove(layer)
        if colour:
            consider_inverses.remove(colour)
            ifcopenshell.util.element.remove_deep2(ifc_file, colour)
        if texture:
            consider_inverses.remove(texture)
            ifcopenshell.util.element.remove_deep2(ifc_file, texture)

        for shape_aspect in shape_aspects:
            cls.remove_representation_items_from_shape_aspect([representation_item], shape_aspect)

        if representation:
            new_items = tuple(set(representation.Items) - {representation_item})
            if not new_items:
                return
            representation.Items = new_items
        also_consider = list(consider_inverses)
        ifcopenshell.util.element.remove_deep2(ifc_file, representation_item, also_consider=also_consider)

        tool.Model.unmark_manual_booleans(element, [b.id() for b in boolean_results_to_remove])
        for boolean_result in boolean_results_to_remove:
            cls.remove_representation_item(boolean_result, element)

    @classmethod
    def create_shape_aspect(
        cls,
        product_shape: ifcopenshell.entity_instance,
        base_representation: ifcopenshell.entity_instance,
        items: list[ifcopenshell.entity_instance],
        previous_shape_aspect: Optional[ifcopenshell.entity_instance] = None,
    ) -> ifcopenshell.entity_instance:
        """
        > `product_shape` - IfcProductDefinitionShape or IfcRepresentationMap\n
        > `base_representation` - base representation to get context attributes from\n
        > `items` - representation items\n
        > `previous_shape_aspect` - (optional) previous shape aspect, if provided\n
        items will be removed the previous shape aspect first\n

        < IfcShapeAspect
        """

        if previous_shape_aspect is not None:
            cls.remove_representation_items_from_shape_aspect(items, previous_shape_aspect)

        shape_aspect = tool.Ifc.get().createIfcShapeAspect(
            PartOfProductDefinitionShape=product_shape, ShapeRepresentations=()
        )
        # keep IfcShapeAspect and IfcShapeRepresentation valid
        rep = tool.Geometry.add_shape_aspect_representation(shape_aspect, base_representation)
        rep.Items = items

        return shape_aspect

    @classmethod
    def remove_representation_items_from_shape_aspect(
        cls, representation_items: list[ifcopenshell.entity_instance], shape_aspect: ifcopenshell.entity_instance
    ) -> None:
        ifc_file = tool.Ifc.get()
        # as shape aspect might have multiple representations
        # it's easier to find it from the item
        representation = None
        for inverse in ifc_file.get_inverse(representation_items[0]):
            if inverse.is_a("IfcShapeRepresentation") and shape_aspect in inverse.OfShapeAspect:
                representation = inverse
                break

        assert representation
        # removing last item would make representation invalid
        if len(representation.Items) == len(representation_items):
            # removing last representation would make shape aspect invalid.
            # remove shape aspect first otherwise remove_representation won't remove it because of the inverse
            if len(shape_aspect.ShapeRepresentations) == 1:
                ifc_file.remove(shape_aspect)
            ifcopenshell.api.geometry.remove_representation(ifc_file, representation=representation)
        else:
            items = set(representation.Items) - set(representation_items)
            representation.Items = tuple(items)

    @classmethod
    def add_representation_item_to_shape_aspect(
        cls, representation_items: list[ifcopenshell.entity_instance], shape_aspect: ifcopenshell.entity_instance
    ) -> None:
        """NOTE: we assume that all items belonged to the same representation and to the same shape aspect"""
        ifc_file = tool.Ifc.get()
        previous_shape_aspect = None
        base_representation = None
        for inverse in ifc_file.get_inverse(representation_items[0]):
            if inverse.is_a("IfcShapeRepresentation"):
                if inverse.OfShapeAspect:
                    # item is already added to the shape aspect
                    if inverse.OfShapeAspect[0] == shape_aspect:
                        return
                    previous_shape_aspect = inverse.OfShapeAspect[0]
                else:
                    base_representation = inverse

        # remove item from previous shape aspect
        if previous_shape_aspect:
            cls.remove_representation_items_from_shape_aspect(representation_items, previous_shape_aspect)
        assert base_representation
        shape_aspect_representation = cls.get_shape_aspect_representation(
            shape_aspect, base_representation, create_new=True
        )
        shape_aspect_representation.Items = shape_aspect_representation.Items + tuple(representation_items)

    @classmethod
    def get_shape_aspect_representation(
        cls,
        shape_aspect: ifcopenshell.entity_instance,
        base_representation: ifcopenshell.entity_instance,
        create_new: bool = False,
    ) -> Union[ifcopenshell.entity_instance, None]:
        for representation in shape_aspect.ShapeRepresentations:
            if (
                representation.ContextOfItems == base_representation.ContextOfItems
                and representation.RepresentationIdentifier == base_representation.RepresentationIdentifier
                and representation.RepresentationType == base_representation.RepresentationType
            ):
                return representation

        if not create_new:
            return None

        return cls.add_shape_aspect_representation(shape_aspect, base_representation)

    @classmethod
    def add_shape_aspect_representation(
        cls, shape_aspect: ifcopenshell.entity_instance, base_representation: ifcopenshell.entity_instance
    ) -> ifcopenshell.entity_instance:
        shape_aspect_representation = tool.Ifc.get().createIfcShapeRepresentation(
            ContextOfItems=base_representation.ContextOfItems,
            RepresentationIdentifier=base_representation.RepresentationIdentifier,
            RepresentationType=base_representation.RepresentationType,
        )
        shape_aspect.ShapeRepresentations = shape_aspect.ShapeRepresentations + (shape_aspect_representation,)
        return shape_aspect_representation

    @classmethod
    def get_shape_aspect_representation_for_item(
        cls, shape_aspect: ifcopenshell.entity_instance, representation_item: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        ifc_file = tool.Ifc.get()
        for inverse in ifc_file.get_inverse(representation_item):
            if inverse.is_a("IfcShapeRepresentation"):
                if inverse.OfShapeAspect:
                    if inverse.OfShapeAspect[0] == shape_aspect:
                        return inverse

    @classmethod
    def get_item_base_representation(
        cls, item: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The shape representation an item is part of, not counting shape aspect representations."""
        for inverse in tool.Ifc.get().get_inverse(item):
            if inverse.is_a("IfcShapeRepresentation") and not inverse.OfShapeAspect:
                return inverse

    @classmethod
    def get_representation_product_shape(
        cls, representation: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The IfcProductDefinitionShape or IfcRepresentationMap a representation belongs to.

        For an occurrence whose geometry is mapped from its type, an item's representation belongs to the type's
        representation map, which is where shape aspects of that item belong too.
        """
        if representation.OfProductRepresentation:
            return representation.OfProductRepresentation[0]
        if representation.RepresentationMap:
            return representation.RepresentationMap[0]

    @classmethod
    def get_item_shape_aspect(cls, item: ifcopenshell.entity_instance) -> Union[ifcopenshell.entity_instance, None]:
        for inverse in tool.Ifc.get().get_inverse(item):
            if inverse.is_a("IfcShapeRepresentation") and inverse.OfShapeAspect:
                return inverse.OfShapeAspect[0]

    @classmethod
    def get_material_constituent_set(
        cls, element: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The element's material constituent set, which may come from its type."""
        material = ifcopenshell.util.element.get_material(element, should_skip_usage=True)
        if material and material.is_a("IfcMaterialConstituentSet"):
            return material

    @classmethod
    def get_element_single_material(
        cls, element: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The element's material when it's one IfcMaterial for the whole element, which may come from its type."""
        material = ifcopenshell.util.element.get_material(element, should_skip_usage=True)
        if material and material.is_a("IfcMaterial"):
            return material

    @classmethod
    def get_free_constituent_name(
        cls, constituent_set: Union[ifcopenshell.entity_instance, None], name: str, taken: Iterable[str] = ()
    ) -> str:
        """The name, numbered past the set's constituent names and any others taken, as each must be unique."""
        taken = set(taken)
        if constituent_set:
            taken.update(c.Name for c in constituent_set.MaterialConstituents or ())
        result, number = name, 1
        while result in taken:
            number += 1
            result = f"{name} {number}"
        return result

    @classmethod
    def convert_material_to_constituent_set(cls, element: ifcopenshell.entity_instance) -> ifcopenshell.entity_instance:
        """Turn the element's single IfcMaterial into a constituent set, with that material as its first constituent.

        The set replaces the material where it was assigned, on the element or on its type.
        """
        ifc_file = tool.Ifc.get()
        material = cls.get_element_single_material(element)
        assert material
        if ifcopenshell.util.element.get_material(element, should_skip_usage=True, should_inherit=False) == material:
            owner = element
        else:
            owner = ifcopenshell.util.element.get_type(element) or element
        constituent_set = ifcopenshell.api.material.add_material_set(
            ifc_file, name=owner.Name or "Unnamed", set_type="IfcMaterialConstituentSet"
        )
        ifcopenshell.api.material.add_constituent(ifc_file, constituent_set, material, name=material.Name or "Unnamed")
        ifcopenshell.api.material.assign_material(
            ifc_file, products=[owner], type="IfcMaterialConstituentSet", material=constituent_set
        )
        return constituent_set

    @classmethod
    def get_item_constituent(
        cls, element: ifcopenshell.entity_instance, item: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The material constituent an item gets its material from: the one its shape aspect is named after."""
        if not (shape_aspect := cls.get_item_shape_aspect(item)) or not shape_aspect.Name:
            return None
        if not (constituent_set := cls.get_material_constituent_set(element)):
            return None
        return next((c for c in constituent_set.MaterialConstituents or () if c.Name == shape_aspect.Name), None)

    @classmethod
    def apply_shape_aspect_style(
        cls,
        element: ifcopenshell.entity_instance,
        shape_aspect: ifcopenshell.entity_instance,
        item: ifcopenshell.entity_instance,
    ) -> None:
        """Give an item the style of the material constituent its shape aspect is named after, or no style."""
        styles = cls.get_shape_aspect_styles(element, shape_aspect, item)
        style = next((s for s in styles if s.is_a("IfcSurfaceStyle")), styles[0] if styles else None)
        tool.Style.assign_style_to_representation_item(item, style)

    @classmethod
    def assign_items_to_constituent(
        cls,
        element: ifcopenshell.entity_instance,
        items: Iterable[ifcopenshell.entity_instance],
        constituent: ifcopenshell.entity_instance,
    ) -> None:
        """Make items out of a material constituent, through a shape aspect named after it, and style them with it.

        The shape aspect is reused or created where each item's representation belongs (see
        ``get_representation_product_shape``). The style an item had from a previous constituent is removed.
        """
        for item in items:
            if not (base_representation := cls.get_item_base_representation(item)):
                continue
            if not (product_shape := cls.get_representation_product_shape(base_representation)):
                continue
            previous = cls.get_item_shape_aspect(item)
            is_same_aspect = previous and previous.PartOfProductDefinitionShape == product_shape
            if is_same_aspect and previous.Name == constituent.Name:
                shape_aspect = previous
            else:
                if previous:
                    cls.remove_shape_aspect_style_from_item(element, previous, item)
                shape_aspect = next(
                    (a for a in getattr(product_shape, "HasShapeAspects", ()) if a.Name == constituent.Name), None
                )
                if shape_aspect:
                    cls.add_representation_item_to_shape_aspect([item], shape_aspect)
                else:
                    shape_aspect = cls.create_shape_aspect(product_shape, base_representation, [item], previous)
                    shape_aspect.Name = constituent.Name
            cls.apply_shape_aspect_style(element, shape_aspect, item)

    @classmethod
    def unassign_items_from_constituents(
        cls, element: ifcopenshell.entity_instance, items: Iterable[ifcopenshell.entity_instance]
    ) -> None:
        """Take items out of their shape aspects, removing the style they had from its material constituent."""
        for item in items:
            if shape_aspect := cls.get_item_shape_aspect(item):
                cls.remove_shape_aspect_style_from_item(element, shape_aspect, item)
                cls.remove_representation_items_from_shape_aspect([item], shape_aspect)

    @classmethod
    def remove_shape_aspect_style_from_item(
        cls,
        element: ifcopenshell.entity_instance,
        shape_aspect: ifcopenshell.entity_instance,
        item: ifcopenshell.entity_instance,
    ) -> None:
        """Remove the style an item has from its shape aspect's material constituent, keeping other styles."""
        if not item.StyledByItem:
            return
        styles = set(cls.get_shape_aspect_styles(element, shape_aspect, item))
        current = tool.Style.get_representation_item_style(item)
        if current and current in styles:
            tool.Style.assign_style_to_representation_item(item, None)

    @classmethod
    def update_shape_aspect_styles(cls, element: ifcopenshell.entity_instance) -> bool:
        """Restyle the items of an element's shape aspects named after its material constituents.

        For when a constituent's material changes style, so items made out of it follow.

        :return: ``True`` if any item was restyled.
        """
        if not (constituent_set := cls.get_material_constituent_set(element)):
            return False
        names = {c.Name for c in constituent_set.MaterialConstituents or () if c.Name}
        product_shapes = []
        if getattr(element, "Representation", None):
            product_shapes.append(element.Representation)
        product_shapes.extend(getattr(element, "RepresentationMaps", None) or ())
        is_changed = False
        for product_shape in product_shapes:
            for shape_aspect in getattr(product_shape, "HasShapeAspects", ()):
                if shape_aspect.Name not in names:
                    continue
                for representation in shape_aspect.ShapeRepresentations:
                    for item in representation.Items:
                        cls.apply_shape_aspect_style(element, shape_aspect, item)
                        is_changed = True
        return is_changed

    @classmethod
    def reimport_item_objects(cls, item_ids: set[int]) -> None:
        """In item mode (not edit mode), re-import the item objects of these items, e.g. to show a new style."""
        gprops = cls.get_geometry_props()
        if not item_ids or not gprops.representation_obj or bpy.context.mode != "OBJECT":
            return
        cls.sync_item_positions()  # So re-importing keeps moves not yet saved
        for item_obj in gprops.item_objs:
            if not (obj := item_obj.obj):
                continue
            if cls.get_mesh_props(obj.data).ifc_definition_id in item_ids:
                obj.data.materials.clear()  # import_item appends the style's material
                cls.import_item(obj)

    @classmethod
    def get_shape_aspect_styles(
        cls,
        element: ifcopenshell.entity_instance,
        shape_aspect: ifcopenshell.entity_instance,
        representation_item: ifcopenshell.entity_instance,
    ) -> list[ifcopenshell.entity_instance]:
        """update `representation_item` style based on styles connected to the `shape_aspect`
        through material constituents with the same name
        """
        if not shape_aspect.Name:
            return []

        # get material connected to the shape aspect with material constituent name
        material = ifcopenshell.util.element.get_material(element, should_skip_usage=True)
        if not material or not material.is_a("IfcMaterialConstituentSet") or not material.MaterialConstituents:
            return []

        matching_constituent = next((c for c in material.MaterialConstituents if c.Name == shape_aspect.Name), None)
        if matching_constituent is None:
            return []

        constituent_material = matching_constituent.Material
        if not constituent_material.HasRepresentation:
            return []

        # get shape aspect representation for item
        shape_aspect_representation = cls.get_shape_aspect_representation_for_item(shape_aspect, representation_item)

        # get the styles for this context
        material_representation = None
        for r in constituent_material.HasRepresentation[0].Representations:
            if r.ContextOfItems == shape_aspect_representation.ContextOfItems:
                material_representation = r
                break

        if material_representation is None:
            return []

        styles = [s for s in tool.Ifc.get().traverse(material_representation) if s.is_a("IfcPresentationStyle")]
        return styles

    @classmethod
    def delete_opening_object_placement(cls, placement: ifcopenshell.entity_instance) -> None:
        model = tool.Ifc.get()
        ifcopenshell.util.element.remove_deep2(model, placement)

    @classmethod
    def get_blender_offset_type(cls, obj: bpy.types.Object) -> Optional[str]:
        props = tool.Georeference.get_georeference_props()
        if props.has_blender_offset:
            props = tool.Blender.get_object_bim_props(obj)
            if (result := props.blender_offset_type) == "NONE":
                result = props.blender_offset_type = "OBJECT_PLACEMENT"
            return result

    @classmethod
    def has_geometry_without_styles(cls, mesh: bpy.types.Mesh) -> bool:
        """Check if mesh has geometry without styles.

        Detects geometry without styles based on how
        MaterialCreator works - will check if either
        mesh has no material slots or has an empty material slot.
        """
        return not mesh.materials or any(m is None for m in mesh.materials)

    @classmethod
    def get_representation_styles(
        cls, representation: ifcopenshell.entity_instance
    ) -> set[ifcopenshell.entity_instance]:
        """Return a set of styles assigned to the representation directly."""

        styles = set()

        # Get all stylable representation items.
        items = []
        for item in representation.Items:
            if item.is_a("IfcMappedItem"):
                items.extend(item.MappingSource.MappedRepresentation.Items)
            if item.is_a("IfcBooleanResult"):
                operand = item.FirstOperand
                while True:
                    items.append(operand)
                    if operand.is_a("IfcBooleanResult"):
                        operand = operand.FirstOperand
                    else:
                        break
            items.append(item)

        for item in items:
            if not item.StyledByItem:
                continue
            current_styles = list(item.StyledByItem[0].Styles)
            while current_styles:
                style = current_styles.pop()
                if style.is_a("IfcPresentationStyle"):
                    styles.add(style)
                elif style.is_a("IfcPresentationStyleAssignment"):
                    current_styles.extend(style.Styles)

        return styles

    @classmethod
    def get_inherited_material_style(
        cls, element: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        if element.is_a("IfcTypeProduct"):
            return
        element_type = ifcopenshell.util.element.get_type(element)
        if not element_type:
            return
        materials = ifcopenshell.util.element.get_materials(element_type)
        if not materials:
            return
        material_style = tool.Material.get_style(materials[0])
        return material_style

    @classmethod
    def should_use_immediate_representation(cls, element: ifcopenshell.entity_instance, apply_openings: bool) -> bool:
        use_immediate_repr = apply_openings and bool(getattr(element, "HasOpenings", None))
        use_immediate_repr = use_immediate_repr or cls.has_material_style_override(element)
        return use_immediate_repr

    @classmethod
    def get_openings(cls, element: ifcopenshell.entity_instance) -> Generator[ifcopenshell.entity_instance]:
        """Get element openings as IfcRelVoidsElements.

        Use `.RelatedOpeningElement` to get the opening element.
        """
        # TODO: replace everywhere with util method.
        return ifcopenshell.util.element.get_openings(element)

    @classmethod
    def has_openings(cls, element: ifcopenshell.entity_instance) -> bool:
        # TODO: replace everywhere with util method.
        return ifcopenshell.util.element.has_openings(element)

    @classmethod
    def get_elements_by_representation(
        cls, representation: ifcopenshell.entity_instance
    ) -> set[ifcopenshell.entity_instance]:
        return ifcopenshell.util.element.get_elements_by_representation(tool.Ifc.get(), representation)

    @classmethod
    def sync_item_positions(cls) -> None:
        props = tool.Geometry.get_geometry_props()
        if not props.representation_obj:
            return
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        rep_obj = props.representation_obj

        rep_matrix = cls.get_true_matrix_world(rep_obj)
        rep_matrix_i = np.linalg.inv(rep_matrix)

        builder = ifcopenshell.util.shape_builder.ShapeBuilder(tool.Ifc.get())
        has_changed = False

        for item_obj in props.item_objs:
            if not (obj := item_obj.obj) or not tool.Ifc.is_moved(obj):
                continue
            item = cls.get_active_representation(obj)
            assert item
            if item.is_a("IfcSweptAreaSolid"):
                has_changed = True
                old_position = item.Position

                if np.allclose(np.array(rep_matrix), np.array(obj.matrix_world), atol=1e-4):
                    if old_position:
                        item.Position = None
                        ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), old_position)
                    continue

                position = rep_matrix_i @ np.array(obj.matrix_world)
                position[:, 3][0:3] /= unit_scale
                item.Position = builder.create_axis2_placement_3d_from_matrix(position)
                if old_position:
                    ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), old_position)
            elif item.is_a("IfcHalfSpaceSolid"):
                has_changed = True
                surface = item.BaseSurface
                if surface.is_a("IfcPlane"):
                    position = surface.Position
                    m = Matrix(ifcopenshell.util.placement.get_placement(position, should_return_si=True).tolist())

                    new_m = rep_matrix_i @ np.array(obj.matrix_world)
                    new_m[:3, :3] /= np.linalg.norm(new_m[:3, :3], axis=0)
                    new_m[:3, 3] /= unit_scale
                    surface.Position = builder.create_axis2_placement_3d_from_matrix(new_m)
                    ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), position)

        if has_changed:
            cls.reload_representation(rep_obj)
            tool.Root.reload_item_decorator()

    @classmethod
    def get_nested_item_ids(cls, item: ifcopenshell.entity_instance) -> set[int]:
        """The item's id, and the ids of the items inside it if it is a boolean or CSG solid."""
        results = {item.id()}
        if item.is_a("IfcBooleanResult"):
            results.update(cls.get_nested_item_ids(item.FirstOperand))
            results.update(cls.get_nested_item_ids(item.SecondOperand))
        elif item.is_a("IfcCsgSolid"):
            results.update(cls.get_nested_item_ids(item.TreeRootExpression))
        return results

    @classmethod
    def get_listed_item_ids(cls, props: BIMObjectGeometryProperties) -> dict[int, set[int]]:
        """Each item in the representation items list, mapped to its own and its nested item ids."""
        ifc_file = tool.Ifc.get()
        results: dict[int, set[int]] = {}
        for ui_item in props.items:
            try:
                results[ui_item.ifc_definition_id] = cls.get_nested_item_ids(ifc_file.by_id(ui_item.ifc_definition_id))
            except RuntimeError:
                continue  # The list is stale
        return results

    @classmethod
    def get_edit_mesh_objects(cls) -> list[bpy.types.Object]:
        return [o for o in bpy.context.view_layer.objects if o.mode == "EDIT" and isinstance(o.data, bpy.types.Mesh)]

    @classmethod
    def get_selected_representation_items(cls, props: BIMObjectGeometryProperties) -> set[int]:
        """Ids of the listed items whose geometry is selected in the viewport.

        In item mode, those whose item objects are selected. In edit mode, those with a selected vertex in an edited
        item object, or a selected face in an edited element mesh.
        """
        selected: set[int] = set()
        if bpy.context.mode == "EDIT_MESH":
            for obj in cls.get_edit_mesh_objects():
                bm = bmesh.from_edit_mesh(obj.data)
                if cls.is_representation_item(obj):
                    if any(v.select for v in bm.verts):
                        selected.add(cls.get_mesh_props(obj.data).ifc_definition_id)
                elif item_id_layer := bm.faces.layers.int.get("ios_item_ids"):
                    selected.update(face[item_id_layer] for face in bm.faces if face.select)
        elif (gprops := cls.get_geometry_props()).representation_obj:
            for item_obj in gprops.item_objs:
                if (obj := item_obj.obj) and obj.select_get():
                    selected.add(cls.get_mesh_props(obj.data).ifc_definition_id)
        return {ui_id for ui_id, item_ids in cls.get_listed_item_ids(props).items() if item_ids & selected}

    @classmethod
    def follow_active_representation_item(cls) -> None:
        """In item mode, highlight the active item object's row in the representation items list.

        Sets the raw index, so the list's update callback doesn't change the selection. Covers item edit mode too,
        where selecting a vertex of another edited item makes it the active object.
        """
        gprops = cls.get_geometry_props()
        if not (rep_obj := gprops.representation_obj) or not (obj := bpy.context.active_object):
            return
        if not cls.is_representation_item(obj):
            return
        props = cls.get_object_geometry_props(rep_obj)
        if not props.is_editing:
            return
        item_id = cls.get_mesh_props(obj.data).ifc_definition_id
        listed = cls.get_listed_item_ids(props)
        for index, ui_item in enumerate(props.items):
            if item_id in listed.get(ui_item.ifc_definition_id, ()):
                if props.active_item_index != index:
                    props["active_item_index"] = index
                return

    @classmethod
    def select_representation_items_in_scene(
        cls,
        props: BIMObjectGeometryProperties,
        ui_item_ids: Iterable[int],
        state: bool = True,
        extend: bool = False,
    ) -> None:
        """Select, or with ``state`` False deselect, the geometry of items in the representation items list.

        In item mode, their item objects, the first becoming the active object. In edit mode, all of an edited item
        object, or the faces of an edited element mesh that come from them. Otherwise does nothing.

        :param extend: Leave the rest of the selection as it is, instead of deselecting it.
        """
        listed = cls.get_listed_item_ids(props)
        ui_item_ids = list(ui_item_ids)
        item_ids: set[int] = set().union(*(listed.get(i, set()) for i in ui_item_ids))

        context = bpy.context
        if context.mode == "EDIT_MESH":
            for obj in cls.get_edit_mesh_objects():
                bm = bmesh.from_edit_mesh(obj.data)
                if cls.is_representation_item(obj):
                    if cls.get_mesh_props(obj.data).ifc_definition_id in item_ids:
                        value = state
                    elif not extend:
                        value = False
                    else:
                        continue
                    for elements in (bm.verts, bm.edges, bm.faces):
                        for element in elements:
                            element.select = value
                elif item_id_layer := bm.faces.layers.int.get("ios_item_ids"):
                    if state:
                        keep = [f for f in bm.faces if f.select] if extend else []
                        keep += [f for f in bm.faces if f[item_id_layer] in item_ids]
                    else:
                        # Deselecting a face also deselects the vertices it shares, so reselect what stays selected
                        keep = [f for f in bm.faces if f.select and f[item_id_layer] not in item_ids] if extend else []
                    for elements in (bm.verts, bm.edges, bm.faces):
                        for element in elements:
                            element.select = False
                    for face in keep:
                        face.select_set(True)
                else:
                    continue
                bm.select_flush_mode()
                bmesh.update_edit_mesh(obj.data)
            return

        gprops = cls.get_geometry_props()
        if not gprops.representation_obj:
            return
        active_item_ids = listed.get(ui_item_ids[0], set()) if state and ui_item_ids else set()
        active_obj = None
        for item_obj in gprops.item_objs:
            if not (obj := item_obj.obj):
                continue
            item_id = cls.get_mesh_props(obj.data).ifc_definition_id
            if item_id in item_ids:
                tool.Blender.set_object_selection(obj, state)
            elif not extend:
                tool.Blender.set_object_selection(obj, False)
            if item_id in active_item_ids:
                active_obj = obj
        if active_obj:
            context.view_layer.objects.active = active_obj

    @classmethod
    def import_item_attributes(cls, obj: bpy.types.Object) -> None:
        props = tool.Geometry.get_mesh_props(obj.data)
        props.item_attributes.clear()
        element = tool.Ifc.get_entity(tool.Geometry.get_geometry_props().representation_obj)
        if tool.Model.get_usage_type(element) == "LAYER3":
            return  # All LAYER3 attributes are parametrically determined from the IfcMaterialLayerSet

        item = tool.Ifc.get().by_id(props.ifc_definition_id)
        allowed_attributes = [
            a.name()
            for a in item.declaration.as_entity().all_attributes()
            if a.type_of_attribute()._is("IfcLengthMeasure")
        ]

        def callback(attr_name: str, *_) -> Union[None, Literal[False]]:
            if attr_name not in allowed_attributes:
                return False
            return None

        bonsai.bim.helper.import_attributes(item, props.item_attributes, callback=callback)

        profile = None
        if item.is_a("IfcSweptAreaSolid"):
            profile = item.SweptArea
        if profile is None or profile.ProfileName is None:
            item_profile = "-"
        else:
            item_profile = str(profile.id())
        props.item_profile = item_profile

    @classmethod
    def update_item_attributes(cls, obj: bpy.types.Object) -> None:
        props = tool.Geometry.get_mesh_props(obj.data)
        ifc_file = tool.Ifc.get()

        item = ifc_file.by_id(props.ifc_definition_id)
        for attribute in props.item_attributes:
            setattr(item, attribute.name, attribute.get_value())

        if item.is_a("IfcSweptAreaSolid"):
            item_profile = props.item_profile
            profile = item.SweptArea
            profile_name: Union[str, None] = profile.ProfileName
            if item_profile == "-":
                if profile_name is not None:
                    profile = ifcopenshell.util.element.copy_deep(ifc_file, profile)
                    profile.ProfileName = None
                    item.SweptArea = profile
            else:
                item.SweptArea = ifc_file.by_id(int(item_profile))
                if profile_name is None and not ifc_file.get_inverse(profile):
                    ifcopenshell.api.profile.remove_profile(ifc_file, profile)

    @classmethod
    def import_item(cls, obj: bpy.types.Object) -> None:
        props = tool.Geometry.get_geometry_props()
        rep_obj = props.representation_obj
        tool.Loader.settings.contexts = ifcopenshell.util.representation.get_prioritised_contexts(tool.Ifc.get())
        tool.Loader.settings.context_settings = tool.Loader.create_settings()
        tool.Loader.settings.gross_context_settings = tool.Loader.create_settings(is_gross=True)
        assert isinstance(obj.data, bpy.types.Mesh)
        item = tool.Geometry.get_active_representation(obj)
        assert item
        obj.data.clear_geometry()

        rep_matrix = cls.get_true_matrix_world(rep_obj)
        if item.is_a("IfcHalfSpaceSolid"):
            bm = bmesh.new()
            bmesh.ops.create_grid(bm, size=0.5)
            bm.verts.ensure_lookup_table()
            bm.edges.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            bm.to_mesh(obj.data)
            bm.free()

            position = ifcopenshell.util.placement.get_placement(item.BaseSurface.Position, should_return_si=True)
            obj.matrix_world = Matrix((rep_matrix @ position).tolist())
        else:
            if item.is_a("IfcVertex"):
                unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
                verts = np.array([item.VertexGeometry.Coordinates], dtype=np.float64) * unit_scale
                verts, cartesian_point_offset = tool.Loader.shift_far_vertices(verts)
                obj.data.from_pydata(verts.tolist(), [], [])
            else:
                geometry = tool.Loader.create_generic_shape(item)
                verts, cartesian_point_offset = tool.Loader.get_rebased_vertices(geometry)
                tool.Loader.convert_geometry_to_mesh(geometry, obj.data, verts=verts)

                if ios_materials := list(obj.data["ios_materials"]):
                    material = tool.Ifc.get_object(tool.Ifc.get().by_id(ios_materials[0]))
                    obj.data.materials.append(material)

            # An item with far away coordinates gets its own offset, like a representation does.
            cls.record_item_offset(obj, cartesian_point_offset)
            obj.matrix_world = Matrix(tool.Loader.apply_cartesian_point_offset(obj.data, rep_matrix).tolist())

        if is_swept_area := item.is_a("IfcSweptAreaSolid"):
            position = item.Position
            # Positional is optional only for SweptAreaSolid.
            if position or not is_swept_area:
                position = ifcopenshell.util.placement.get_placement(position, should_return_si=True)
                item_matrix = Matrix((rep_matrix @ position).tolist())

                transformation = obj.matrix_world.inverted() @ item_matrix
                transformation_i = transformation.inverted()

                obj.matrix_world = item_matrix
                obj.data.transform(transformation_i)
                # The vertices are now in the item's own frame.
                cls.record_item_offset(obj, np.zeros(3))
            cls.record_object_position(obj)

        # ADD THIS AT THE END - Store initial vertex order for annotations
        if rep_obj and (element := tool.Ifc.get_entity(rep_obj)):
            if element.is_a("IfcAnnotation") and element.ObjectType in {
                "TEXT_LEADER",
                "DIMENSION",
                "RADIUS",
                "DIAMETER",
                "ANGLE",
                "FALL",
                "SLOPE_ANGLE",
                "SLOPE_FRACTION",
                "SLOPE_PERCENT",
                "STAIR_ARROW",
                "PLAN_LEVEL",
                "SECTION_LEVEL",
                "SECTION",
                "ELEVATION",
            }:
                # Store the initial first vertex position
                if isinstance(obj.data, bpy.types.Mesh) and obj.data.vertices:
                    obj.data["bonsai_first_vert_co"] = obj.data.vertices[0].co[:]

    @classmethod
    def disable_item_mode(cls) -> None:
        props = tool.Geometry.get_geometry_props()
        if props.representation_obj:
            if cls.get_object_geometry_props(props.representation_obj).is_editing and tool.Ifc.get_entity(
                props.representation_obj
            ):
                cls.disable_editing_representation_items(props.representation_obj)
            props.representation_obj.hide_set(False)
            cls.unlock_object(props.representation_obj)
            tool.Blender.set_active_object(props.representation_obj)
            cls.sync_item_positions()
            representation = cls.get_active_representation(props.representation_obj)
            assert representation
            ifcopenshell.api.geometry.validate_type(tool.Ifc.get(), representation)
            props.is_changing_mode = True
            if props.mode != "OBJECT":
                props.mode = "OBJECT"
            props.is_changing_mode = False
        props.representation_obj = None
        tool.Feature.get_boolean_props().is_editing = False

    @classmethod
    def get_face_surface_axes(
        cls, element: Union[ifcopenshell.entity_instance, None], context: ifcopenshell.entity_instance
    ) -> tuple[Union[npt.NDArray[np.float64], None], Union[npt.NDArray[np.float64], None]]:
        """The normal and local x of the face surface an element has in a context

        A structural surface item's plane gives its local axes, which a new
        face replacing it keeps.

        :return: normal and local x, or None and None if it has no face surface
        """
        if element is None:
            return None, None
        representation = ifcopenshell.util.representation.get_representation(element, context)
        if representation is None:
            return None, None
        for item in representation.Items:
            if item.is_a("IfcFaceSurface") and item.FaceSurface.is_a("IfcPlane"):
                matrix = ifcopenshell.util.placement.get_placement(item.FaceSurface.Position)
                return matrix[:3, 2], matrix[:3, 0]
        return None, None

    @classmethod
    def is_structural_face_mesh(cls, obj: bpy.types.Object, context: ifcopenshell.entity_instance) -> bool:
        """Whether updating the object's representation in a context makes a structural face

        A mesh with polygons in the Reference GRAPH_VIEW context is the face of
        a structural surface member or connection.
        """
        return (
            context.ContextIdentifier == "Reference"
            and getattr(context, "TargetView", None) == "GRAPH_VIEW"
            and isinstance(obj.data, bpy.types.Mesh)
            and len(obj.data.polygons) > 0
        )

    @classmethod
    def add_structural_face_representation(
        cls, obj: bpy.types.Object, context: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The object's mesh as a Face topology representation of one IfcFaceSurface

        The face keeps the normal side and local x of the face it replaces,
        as they are a structural surface item's local axes.

        :return: IfcTopologyRepresentation, or None if the mesh is not one planar face
        """
        assert isinstance(obj.data, bpy.types.Mesh)
        ifc_file = tool.Ifc.get()
        verts = tool.Blender.get_verts_coordinates(obj.data.vertices).astype("d")
        if (coordinate_offset := cls.get_cartesian_point_offset(obj)) is not None:
            verts += coordinate_offset
        verts /= ifcopenshell.util.unit.calculate_unit_scale(ifc_file)
        faces = [p.vertices[:] for p in obj.data.polygons]
        normal, x_axis = cls.get_face_surface_axes(tool.Ifc.get_entity(obj), context)
        builder = ifcopenshell.util.shape_builder.ShapeBuilder(ifc_file)
        try:
            outer, inners = builder.get_mesh_boundaries(verts, faces)
            face = builder.face_surface(verts[outer], [verts[i] for i in inners], normal=normal, x_axis=x_axis)
        except ValueError:
            return None
        return ifc_file.createIfcTopologyRepresentation(context, context.ContextIdentifier, "Face", [face])

    @classmethod
    def edit_meshlike_item(
        cls, obj: bpy.types.Object, reload: bool = True
    ) -> Union[ifcopenshell.entity_instance, None]:
        """
        :param reload: Reload the representation object afterwards. Pass ``False`` when editing several items
            at once and reload once at the end.
        :return: New IfcRepresentationItem or ``None`` if mesh hasn't changed.
        """
        item = tool.Geometry.get_active_representation(obj)
        assert item
        assert isinstance(obj.data, (bpy.types.Curve, bpy.types.Mesh))
        mprops = tool.Geometry.get_mesh_props(obj.data)
        if mprops.mesh_checksum == cls.get_mesh_checksum(obj.data):
            return
        builder = ifcopenshell.util.shape_builder.ShapeBuilder(tool.Ifc.get())
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())

        props = tool.Geometry.get_geometry_props()
        rep_obj = props.representation_obj
        assert rep_obj
        assert isinstance(obj.data, bpy.types.Mesh)
        verts = tool.Blender.get_verts_coordinates(obj.data.vertices)
        verts = verts.astype("d")
        if (coordinate_offset := tool.Geometry.get_cartesian_point_offset(obj)) is not None:
            verts += coordinate_offset
        verts /= unit_scale

        faces = [p.vertices[:] for p in obj.data.polygons]
        if item.is_a("IfcAdvancedBrep"):
            new_item = builder.faceted_brep(verts, faces)
        elif item.is_a("IfcVertex"):
            new_item = builder.vertex(verts[0])
        elif item.is_a("IfcEdge"):
            new_item = builder.edge(start=verts[0], end=verts[1])
        elif item.is_a("IfcFaceSurface"):
            # The mesh of a face is triangulated: the face is the union of its polygons
            outer, inners = builder.get_mesh_boundaries(verts, faces)
            matrix = ifcopenshell.util.placement.get_placement(item.FaceSurface.Position)
            new_item = builder.face_surface(
                verts[outer], [verts[i] for i in inners], normal=matrix[:3, 2], x_axis=matrix[:3, 0]
            )
        elif item.is_a("IfcFace"):
            outer, inners = builder.get_mesh_boundaries(verts, faces)
            new_item = builder.face(verts[outer], [verts[i] for i in inners])
        else:
            new_item = builder.mesh(verts, faces)
        for inverse in tool.Ifc.get().get_inverse(item):
            ifcopenshell.util.element.replace_attribute(inverse, item, new_item)
        ifcopenshell.util.element.remove_deep2(tool.Ifc.get(), item)
        cls.name_item_object(obj, new_item)
        tool.Ifc.link(new_item, obj.data)
        if new_item.is_a("IfcEdge") and (element := tool.Ifc.get_entity(rep_obj)):
            tool.Structural.turn_axis_off_edge(element, verts[0], verts[1])
        if reload:
            cls.reload_representation(rep_obj)
        return new_item

    @classmethod
    def is_separable_item(cls, item: ifcopenshell.entity_instance) -> bool:
        """Whether an item is a mesh whose faces can be separated into another item, or joined with others."""
        return item.is_a("IfcTessellatedFaceSet") or item.is_a("IfcFacetedBrep")

    @classmethod
    def separate_selected_faces(cls, obj: bpy.types.Object) -> Union[bpy.types.Object, None]:
        """Move an item object's selected faces into a new item, with the same style, shape aspect and layers.

        A face is selected when all its vertices are, as left by edit mode. The new item is added to the same
        representation, and its object is imported like the other item objects.

        :return: The new item's object, or ``None`` if no faces, or all of them, are selected.
        """
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        item = cls.get_active_representation(obj)
        assert item and cls.is_separable_item(item)

        selected_verts = {v.index for v in mesh.vertices if v.select}
        selected_faces = [p.index for p in mesh.polygons if all(v in selected_verts for v in p.vertices)]
        if not selected_faces or len(selected_faces) == len(mesh.polygons):
            return None

        # The new item's faces, with their vertices renumbered
        coordinates = tool.Blender.get_verts_coordinates(mesh.vertices).astype("d")
        old_faces = [mesh.polygons[i].vertices[:] for i in selected_faces]
        used_verts = sorted({v for face in old_faces for v in face})
        new_indices = {v: i for i, v in enumerate(used_verts)}
        verts = coordinates[used_verts]
        faces = [[new_indices[v] for v in face] for face in old_faces]

        # Take them out of the original, with the edges and vertices only they used
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in selected_faces], context="FACES_ONLY")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
        bm.to_mesh(mesh)
        bm.free()
        item = cls.edit_meshlike_item(obj, reload=False) or item

        new_item = cls.add_meshlike_item_like(item, verts, faces)
        return cls.create_item_object(new_item, obj)

    @classmethod
    def add_meshlike_item_from_object(
        cls, obj: bpy.types.Object, source_item: ifcopenshell.entity_instance
    ) -> ifcopenshell.entity_instance:
        """Make a new item from a mesh object split off another item, which becomes the new item's object.

        The item goes in the source item's representation, with its style, shape aspect and layers. It's a faceted
        brep in a brep representation, else a polygonal face set.
        """
        props = cls.get_geometry_props()
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        verts = tool.Blender.get_verts_coordinates(mesh.vertices).astype("d")
        item = cls.add_meshlike_item_like(source_item, verts, [p.vertices[:] for p in mesh.polygons])
        cls.name_item_object(obj, item)
        tool.Ifc.link(item, mesh)
        props.add_item_object(obj, item)
        return item

    @classmethod
    def add_meshlike_item_like(
        cls, source_item: ifcopenshell.entity_instance, verts: npt.NDArray[np.float64], faces: list
    ) -> ifcopenshell.entity_instance:
        """Add a mesh item next to ``source_item``, with its style, shape aspect and layers.

        :param verts: In metres, as in the item objects, before the representation's coordinate offset.
        :return: A faceted brep in a brep representation, else a polygonal face set.
        """
        ifc_file = tool.Ifc.get()
        rep_obj = cls.get_geometry_props().representation_obj
        assert rep_obj
        verts = verts.copy()
        if (coordinate_offset := cls.get_cartesian_point_offset(rep_obj)) is not None:
            verts += coordinate_offset
        verts /= ifcopenshell.util.unit.calculate_unit_scale(ifc_file)

        representation = cls.get_item_base_representation(source_item)
        assert representation
        builder = ifcopenshell.util.shape_builder.ShapeBuilder(ifc_file)
        if representation.RepresentationType in ("Brep", "AdvancedBrep") or source_item.is_a("IfcManifoldSolidBrep"):
            item = builder.faceted_brep(verts, faces)
        else:
            item = builder.mesh(verts, faces)
        representation.Items = list(representation.Items) + [item]
        cls.copy_item_associations(source_item, item)
        return item

    @classmethod
    def copy_item_associations(cls, source_item: ifcopenshell.entity_instance, item: ifcopenshell.entity_instance):
        """Give a new item split off another the other's surface style, shape aspect and layers."""
        ifc_file = tool.Ifc.get()
        for styled_item in source_item.StyledByItem:
            styles = styled_item.Styles
            if styles and styles[0].is_a("IfcPresentationStyleAssignment"):
                styles = styles[0].Styles
            if style := next((s for s in styles if s.is_a("IfcSurfaceStyle")), None):
                tool.Style.assign_style_to_representation_item(item, style)
        if shape_aspect := cls.get_item_shape_aspect(source_item):
            cls.add_representation_item_to_shape_aspect([item], shape_aspect)
        layers = getattr(source_item, "LayerAssignment", None) or getattr(source_item, "LayerAssignments", ())
        for layer in layers:
            ifcopenshell.api.layer.assign_layer(ifc_file, items=[item], layer=layer)

    @classmethod
    def is_separable_profile_item(cls, item: ifcopenshell.entity_instance) -> bool:
        """Whether an item is an extrusion whose profile can be split into other extrusions, or joined with theirs.

        Not for elements whose extrusions follow a layer or profile set, as their profiles are parametric.
        """
        if not item.is_a("IfcExtrudedAreaSolid"):
            return False
        rep_obj = cls.get_geometry_props().representation_obj
        element = tool.Ifc.get_entity(rep_obj) if rep_obj else None
        return not (element and tool.Model.get_usage_type(element))

    @classmethod
    def add_extrusion_like(
        cls,
        source_item: ifcopenshell.entity_instance,
        profile: ifcopenshell.entity_instance,
        position: Union[ifcopenshell.entity_instance, None] = None,
    ) -> ifcopenshell.entity_instance:
        """Add an extrusion of ``profile`` next to ``source_item``, with its direction, depth, style, shape aspect
        and layers.

        :param position: The new extrusion's Position, else a copy of the source's.
        """
        ifc_file = tool.Ifc.get()
        if position is None and source_item.Position:
            position = ifcopenshell.util.element.copy_deep(ifc_file, source_item.Position)
        direction = ifc_file.createIfcDirection(source_item.ExtrudedDirection.DirectionRatios)
        item = ifc_file.createIfcExtrudedAreaSolid(profile, position, direction, source_item.Depth)
        representation = cls.get_item_base_representation(source_item)
        assert representation
        representation.Items = list(representation.Items) + [item]
        cls.copy_item_associations(source_item, item)
        return item

    @classmethod
    def create_item_object(cls, item: ifcopenshell.entity_instance, like_obj: bpy.types.Object) -> bpy.types.Object:
        """Make an item object for a new item, in the same collections as ``like_obj``, imported from IFC."""
        props = cls.get_geometry_props()
        mesh = bpy.data.meshes.new("tmp")
        obj = bpy.data.objects.new("tmp", mesh)
        obj.matrix_world = like_obj.matrix_world
        for collection in like_obj.users_collection:
            collection.objects.link(obj)
        cls.name_item_object(obj, item)
        tool.Ifc.link(item, mesh)
        props.add_item_object(obj, item)
        cls.lock_scale(obj)
        cls.import_item(obj)
        cls.import_item_attributes(obj)
        if not cls.is_movable(item):
            cls.lock_object(obj)
        return obj

    @classmethod
    def split_off_selected_profile_loops(
        cls, obj: bpy.types.Object
    ) -> Union[tuple[ifcopenshell.entity_instance, Union[ifcopenshell.entity_instance, None]], str, None]:
        """Take an edited profile's selected loops out of it, into a new profile.

        Use in edit mode, before leaving it saves what is left. A loop is selected when all its vertices are.

        :return: The new profile and a copy of the item's Position, as the loops are in its frame. ``None`` if no
            loops, or all of them, are selected. An error message if the selected loops aren't a valid profile.
        """
        ifc_file = tool.Ifc.get()
        item = cls.get_active_representation(obj)
        assert item and isinstance(mesh := obj.data, bpy.types.Mesh)
        obj.update_from_editmode()  # So the mesh's vertices, which tell the handle, match the edited ones
        handles = set(tool.Model.get_extrusion_handle_indices(obj))
        bm = bmesh.from_edit_mesh(mesh)
        bm.verts.ensure_lookup_table()
        seen: set[int] = set(handles)
        loops: list[list[int]] = []
        for vert in bm.verts:
            if vert.index in seen:
                continue
            seen.add(vert.index)
            stack, loop = [vert], []
            while stack:
                v = stack.pop()
                loop.append(v.index)
                for edge in v.link_edges:
                    if (other := edge.other_vert(v)).index not in seen:
                        seen.add(other.index)
                        stack.append(other)
            loops.append(loop)
        selected = {i for loop in loops if all(bm.verts[i].select for i in loop) for i in loop}
        if not selected or len(selected) == len(bm.verts) - len(handles):
            return None

        # Export the selected loops from a copy, as leaving edit mode does
        tmp_obj = obj.copy()
        tmp_obj.data = mesh.copy()
        tmp_bm = bmesh.new()
        tmp_bm.from_mesh(tmp_obj.data)
        tmp_bm.verts.ensure_lookup_table()
        bmesh.ops.delete(tmp_bm, geom=[v for v in tmp_bm.verts if v.index not in selected], context="VERTS")
        tmp_bm.to_mesh(tmp_obj.data)
        tmp_bm.free()
        profile = tool.Model.export_profile(tmp_obj)
        tmp_mesh = tmp_obj.data
        bpy.data.objects.remove(tmp_obj)
        bpy.data.meshes.remove(tmp_mesh)
        if not profile:
            return "The selected loops aren't a valid profile"

        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in selected], context="VERTS")
        bmesh.update_edit_mesh(mesh)
        position = ifcopenshell.util.element.copy_deep(ifc_file, item.Position) if item.Position else None
        return profile, position

    @classmethod
    def split_profile_item(cls, item: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
        """Split an extrusion of a composite profile into one extrusion per sub-profile.

        The item keeps the first sub-profile.

        :return: The new extrusions, empty if there is nothing to split or the profile is shared with others.
        """
        ifc_file = tool.Ifc.get()
        profile = item.SweptArea
        if not profile.is_a("IfcCompositeProfileDef") or len(profile.Profiles) < 2:
            return []
        if ifc_file.get_total_inverses(profile) > 1:
            return []
        first, *others = profile.Profiles
        item.SweptArea = first
        new_items = [cls.add_extrusion_like(item, other) for other in others]
        ifc_file.remove(profile)
        return new_items

    @classmethod
    def join_profile_items(
        cls, target: ifcopenshell.entity_instance, items: list[ifcopenshell.entity_instance]
    ) -> Union[str, None]:
        """Give ``target`` a profile made of its own and the other extrusions' profiles. The others aren't removed.

        They must extrude in the same direction, from profiles that don't overlap. The joined extrusion keeps the
        target's depth and plane: the other profiles are flattened onto it along its normal. A profile inside
        another's hole stays an island in it.

        :return: An error message if they can't be joined, else ``None``.
        """
        import shapely
        import shapely.ops

        ifc_file = tool.Ifc.get()

        def get_matrix(item: ifcopenshell.entity_instance) -> npt.NDArray[np.float64]:
            if not item.Position:
                return np.eye(4)
            return np.array(ifcopenshell.util.placement.get_placement(item.Position, should_return_si=True))

        def get_direction(item: ifcopenshell.entity_instance) -> npt.NDArray[np.float64]:
            direction = np.array(item.ExtrudedDirection.DirectionRatios, dtype=float)
            return get_matrix(item)[:3, :3] @ (direction / np.linalg.norm(direction))

        target_matrix_i = np.linalg.inv(get_matrix(target))
        for item in items:
            if not np.allclose(get_direction(item), get_direction(target), atol=1e-6):
                return "Only extrusions in the same direction can be joined"

        # Every profile as edges in the target's frame, with their arcs and circles, in one mesh
        verts: list[Vector] = []
        edges: list[tuple[int, int]] = []
        groups: list[tuple[str, list[int]]] = []
        areas = []
        for item in [target] + items:
            matrix = Matrix((target_matrix_i @ get_matrix(item)).tolist())
            profile_obj = tool.Model.import_profile(item.SweptArea, position=matrix)
            if not profile_obj:
                return f"Couldn't read the profile of {item.is_a()} #{item.id()}"
            profile_mesh = profile_obj.data
            offset = len(verts)
            co = [v.co.copy() for v in profile_mesh.vertices]
            item_edges = [tuple(e.vertices) for e in profile_mesh.edges]
            for group in profile_obj.vertex_groups:
                members = [v.index for v in profile_mesh.vertices if any(g.group == group.index for g in v.groups)]
                groups.append((group.name, [i + offset for i in members]))
            bpy.data.objects.remove(profile_obj)
            bpy.data.meshes.remove(profile_mesh)
            for c in co:
                c.z = 0.0  # Flattened onto the target's plane
            verts.extend(co)
            edges.extend((a + offset, b + offset) for a, b in item_edges)

            # Its area by the even-odd rule, to check for overlaps
            neighbours: dict[int, list[int]] = defaultdict(list)
            for a, b in item_edges:
                neighbours[a].append(b)
                neighbours[b].append(a)
            area = shapely.Polygon()
            visited: set[int] = set()
            for start in neighbours:
                if start in visited:
                    continue
                ring, previous, current = [], None, start
                while current not in visited:
                    visited.add(current)
                    ring.append((co[current].x, co[current].y))
                    following = [n for n in neighbours[current] if n != previous and n not in visited]
                    previous, current = current, (following[0] if following else start)
                if len(ring) > 2:
                    area = area.symmetric_difference(shapely.Polygon(ring).buffer(0))
            if area.area < 1e-8:
                return f"The profile of {item.is_a()} #{item.id()} is edge-on to the active one's plane"
            areas.append(area)

        for i, a in enumerate(areas):
            for b in areas[i + 1 :]:
                if a.intersection(b).area > 1e-4 * min(a.area, b.area):
                    return "Only extrusions whose profiles don't overlap can be joined"

        mesh = bpy.data.meshes.new("tmp")
        mesh.from_pydata(verts, edges, [])
        obj = bpy.data.objects.new("tmp", mesh)
        for name, members in groups:
            obj.vertex_groups.new(name=name).add(members, 1, "REPLACE")
        profile = tool.Model.export_profile(obj)
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)
        if not profile:
            return "The joined profiles aren't a valid profile"

        old_profile = target.SweptArea
        profile.ProfileName = old_profile.ProfileName
        target.SweptArea = profile
        if not ifc_file.get_total_inverses(old_profile):
            ifcopenshell.util.element.remove_deep2(ifc_file, old_profile)
        return None

    @classmethod
    def split_by_loose_parts(cls, obj: bpy.types.Object) -> list[bpy.types.Mesh]:
        # Before .copy() since it also copies the selection.
        selection = tool.Blender.get_objects_selection(bpy.context)

        dup_obj = obj.copy()
        dup_obj.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(dup_obj)

        tool.Blender.select_and_activate_single_object(bpy.context, dup_obj)

        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True, properties=False)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")

        results = []
        for obj in bpy.context.selected_objects:
            results.append(obj.data)
            bpy.data.objects.remove(obj)

        # Preserve original selection.
        tool.Blender.set_objects_selection(*selection)
        return results

    @classmethod
    def copy_data_links(cls, data: bpy.types.Mesh, copied_entities: dict[int, ifcopenshell.entity_instance]) -> None:
        representation = tool.Ifc.get_entity(data)
        representation = copied_entities.get(representation.id(), representation)
        tool.Ifc.link(representation, data)
        if item_ids := data.get("ios_item_ids"):
            data["ios_item_ids"] = [copied_entities.get(i, tool.Ifc.get().by_id(i)).id() for i in item_ids]
        if item_ids := data.get("ios_edges_item_ids"):
            data["ios_edges_item_ids"] = [copied_entities.get(i, tool.Ifc.get().by_id(i)).id() for i in item_ids]

    @classmethod
    def export_mesh_to_tessellation(
        cls, obj: bpy.types.Object, ifc_context: ifcopenshell.entity_instance
    ) -> ifcopenshell.entity_instance:
        ifc_file = tool.Ifc.get()
        builder = ifcopenshell.util.shape_builder.ShapeBuilder(tool.Ifc.get())
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        items = []
        meshes = cls.split_by_loose_parts(obj)
        for mesh in meshes:
            # Skip parts that won't work for tessellation.
            if not mesh.polygons:
                bpy.data.meshes.remove(mesh)
                continue
            verts = [v.co / unit_scale for v in mesh.vertices]
            faces = [p.vertices[:] for p in mesh.polygons]
            item = builder.mesh(verts, faces)
            items.append(item)
            material_index = mesh.polygons[0].material_index
            if materials := list(mesh.materials):
                # TODO: we don't account for multiple materials if they're not on loose parts.
                material = materials[material_index]
                if not material:
                    continue
                if not (style := tool.Ifc.get_entity(material)):
                    style = ifcopenshell.api.style.add_style(ifc_file, name=material.name)
                    if tool.Style.get_use_nodes(material):
                        ifc_class = "IfcSurfaceStyleRendering"
                        attributes = tool.Style.get_surface_rendering_attributes(material)
                    else:
                        ifc_class = "IfcSurfaceStyleShading"
                        attributes = tool.Style.get_surface_shading_attributes(material)
                    ifcopenshell.api.style.add_surface_style(
                        tool.Ifc.get(), style=style, ifc_class=ifc_class, attributes=attributes
                    )
                    tool.Ifc.link(style, material)
                    material.use_fake_user = True
                ifcopenshell.api.style.assign_item_style(tool.Ifc.get(), item=item, style=style)
            bpy.data.meshes.remove(mesh)
        return builder.get_representation(ifc_context, items)

    @classmethod
    def mesh_has_loose_geometry(cls, mesh: bpy.types.Mesh) -> bool:
        """Check if mesh has loose geometry (edges without faces, verts without edges)."""
        bm = tool.Blender.get_bmesh_for_mesh(mesh)

        # Most of the time it will return `False`,
        # so checking verts for being manifold
        # should be the fastest way to proceed in those cases.
        non_manifold_edges = set()
        for vert in bm.verts:
            if not vert.is_manifold:
                # Not all non-manifold verts mean loose geometry
                # e.g. a vert shared by 2 planes.
                if not vert.link_faces:
                    return True
                non_manifold_edges.update(vert.link_edges)

        if not non_manifold_edges:
            return False

        for edge in non_manifold_edges:
            if not edge.link_faces:
                return True
        return False

    @classmethod
    def get_bvh_tree(cls, obj: bpy.types.Object) -> BVHTree:
        bm = tool.Blender.get_bmesh_for_mesh(obj.data)
        bm.transform(obj.matrix_world)
        return BVHTree.FromBMesh(bm)

    @classmethod
    def run_edit_object_placement(cls, obj: bpy.types.Object) -> None:
        return bonsai.core.geometry.edit_object_placement(tool.Ifc, tool.Geometry, tool.Surveyor, obj=obj)

    @classmethod
    def duplicate_ifc_objects(
        cls,
        objects_to_duplicate: Iterable[bpy.types.Object],
        active_object: Optional[bpy.types.Object] = None,
        linked: bool = False,
    ) -> tuple[dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]], Union[bpy.types.Object, None]]:
        """Duplicate IFC objects

        Duplication is surprisingly complicated because you might only select
        part of a group of related items.

        TODO: write some tests and figure out how to make this function
        actually understandable.
        """
        # Handle arrays
        objects_to_duplicate = set(objects_to_duplicate)
        arrays_to_duplicate, array_children = cls.process_arrays_for_duplication(objects_to_duplicate)
        objects_to_duplicate -= array_children
        for child in array_children:
            child.select_set(False)

        new_active_obj = None
        # Track decompositions so they can be recreated after the operation
        decomposition_relationships = tool.Duplicate.get_decomposition_relationships(objects_to_duplicate)
        connection_relationships = tool.Duplicate.get_connection_relationships(objects_to_duplicate)
        # Snapshot port-to-port connections — copy_class disconnects new ports
        # by default, leaving Shift+D duplicates unconnected.
        port_connection_snapshot = tool.Duplicate.get_port_connection_relationships(objects_to_duplicate)
        old_to_new: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]] = {}
        old_obj_name_to_new_obj_name: dict[str, str] = {}

        for obj in objects_to_duplicate:
            new_active = cls._duplicate_ifc_object_once(
                obj,
                active_object,
                linked,
                arrays_to_duplicate,
                old_to_new,
                old_obj_name_to_new_obj_name,
            )
            if new_active is not None:
                new_active_obj = new_active

        # Remap Blender parent relationships for duplicated objects
        for old_obj_name, new_obj_name in old_obj_name_to_new_obj_name.items():
            new_obj = bpy.data.objects.get(new_obj_name)
            if new_obj and new_obj.parent and new_obj.parent.name in old_obj_name_to_new_obj_name:
                # Store world matrix before reparenting to preserve transform
                world_matrix = new_obj.matrix_world.copy()
                new_parent_name = old_obj_name_to_new_obj_name[new_obj.parent.name]
                new_parent = bpy.data.objects.get(new_parent_name)
                if new_parent:
                    new_obj.parent = new_parent
                    # Restore world transform by setting matrix_world
                    new_obj.matrix_world = world_matrix

        # Recreate aggregate relationship
        for old in old_to_new.keys():
            if old.is_a("IfcElementAssembly"):
                tool.Root.recreate_aggregate(old_to_new)

        # Remove connections with old objects and recreates paths
        cls.remove_old_connections(old_to_new)
        tool.Duplicate.recreate_connections(connection_relationships, old_to_new)
        tool.Duplicate.recreate_port_connections(port_connection_snapshot, old_to_new)

        # Recreate decompositions
        tool.Duplicate.recreate_decompositions(decomposition_relationships, old_to_new)
        cls.remove_linked_aggregate_data(old_to_new)

        # In-loop regenerate_wall runs before recreate_connections, so any new
        # walls that just received an IfcRelConnectsPathElements have stale
        # junction geometry — recalculate them now that their connection graph
        # is complete.
        cls._recalculate_walls_with_new_connections(old_to_new)

        bonsai.bim.handler.refresh_ui_data()
        tool.Root.reload_grid_decorator()
        return old_to_new, new_active_obj or active_object

    @classmethod
    def duplicate_ifc_object_n_times(
        cls, source: bpy.types.Object, count: int
    ) -> dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]]:
        """N-way duplicate of a single source.

        Same per-copy semantics as duplicate_ifc_objects (IFC class copy,
        decomposition + connection recreation, body regen for walls), but
        bypasses the set() dedupe and the arrays_to_duplicate pre-scan so
        callers building a fresh array don't pay per-call overhead N times.
        Returns the same old_to_new dict shape, with the source element
        mapping to the N new entities."""
        if count <= 0:
            return {}

        sources = {source}
        decomposition_relationships = tool.Duplicate.get_decomposition_relationships(sources)
        connection_relationships = tool.Duplicate.get_connection_relationships(sources)
        port_connection_snapshot = tool.Duplicate.get_port_connection_relationships(sources)
        old_to_new: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]] = {}
        old_obj_name_to_new_obj_name: dict[str, str] = {}

        for _ in range(count):
            cls._duplicate_ifc_object_once(
                source,
                None,
                False,
                {},
                old_to_new,
                old_obj_name_to_new_obj_name,
                keep_source_selected=True,
            )

        for old_obj_name, new_obj_name in old_obj_name_to_new_obj_name.items():
            new_obj = bpy.data.objects.get(new_obj_name)
            if new_obj and new_obj.parent and new_obj.parent.name in old_obj_name_to_new_obj_name:
                world_matrix = new_obj.matrix_world.copy()
                new_parent_name = old_obj_name_to_new_obj_name[new_obj.parent.name]
                new_parent = bpy.data.objects.get(new_parent_name)
                if new_parent:
                    new_obj.parent = new_parent
                    new_obj.matrix_world = world_matrix

        for old in old_to_new.keys():
            if old.is_a("IfcElementAssembly"):
                tool.Root.recreate_aggregate(old_to_new)

        cls.remove_old_connections(old_to_new)
        tool.Duplicate.recreate_connections(connection_relationships, old_to_new)
        tool.Duplicate.recreate_port_connections(port_connection_snapshot, old_to_new)
        tool.Duplicate.recreate_decompositions(decomposition_relationships, old_to_new)
        cls.remove_linked_aggregate_data(old_to_new)
        cls._recalculate_walls_with_new_connections(old_to_new)
        bonsai.bim.handler.refresh_ui_data()
        tool.Root.reload_grid_decorator()
        return old_to_new

    @classmethod
    def _duplicate_ifc_object_once(
        cls,
        obj: bpy.types.Object,
        active_object: Optional[bpy.types.Object],
        linked: bool,
        arrays_to_duplicate: dict[bpy.types.Object, Any],
        old_to_new: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]],
        old_obj_name_to_new_obj_name: dict[str, str],
        keep_source_selected: bool = False,
    ) -> Optional[bpy.types.Object]:
        """Per-source body of the duplicate flow. Mutates old_to_new and
        old_obj_name_to_new_obj_name in place. Returns new_obj when obj is
        the active_object, else None.

        keep_source_selected: when True, skip the source deselect so batched
        callers can run N iterations without N×2 select flips and without
        needing a post-loop restore on the source."""
        new_active_obj: Optional[bpy.types.Object] = None
        element = tool.Ifc.get_entity(obj)
        if element:
            if element.is_a("IfcAnnotation") and element.ObjectType == "DRAWING":
                tool.Blender.deselect_object(obj)
                return None  # For now, don't copy drawings until we stabilise a bit more. It's tricky.
            elif tool.Geometry.is_locked(element):
                tool.Blender.deselect_object(obj)
                return None
        elif tool.Geometry.is_representation_item(obj):
            cls.duplicate_ifc_item(obj)
            return None

        tracked_opening_type = tool.Model.get_tracked_opening_type(obj)
        is_tracked_opening = bool(tracked_opening_type)
        keep_data_linked = linked and not element and not is_tracked_opening

        # Prior to duplicating, sync the object placement to make decomposition recreation more stable.
        cls.commit_placement_if_moved(obj, apply_scale=False)

        new_obj = obj.copy()
        temp_data = None

        # Currently for optimization we do not apply pending changes (scale or changed .data)
        # to the original and duplicated objects.
        # Keep new object edited if original is.
        if tool.Ifc.is_edited(obj, ignore_scale=True):
            tool.Ifc.edit(new_obj)

        if obj.data and not keep_data_linked:
            # assure root.copy_class won't replace the previous mesh globally
            temp_data = obj.data.copy()
            new_obj.data = temp_data

            # Unlink from previous boolean element
            # and keep object tracked for decorations.
            if is_tracked_opening:
                mprops = tool.Geometry.get_mesh_props(new_obj.data)
                mprops.ifc_boolean_id = 0
                tool.Root.add_tracked_opening(new_obj, tracked_opening_type)

        if obj == active_object:
            new_active_obj = new_obj
        for collection in obj.users_collection:
            collection.objects.link(new_obj)
        if not keep_source_selected:
            obj.select_set(False)
        new_obj.select_set(True)
        old_obj_name_to_new_obj_name[obj.name] = new_obj.name

        if not element:
            return new_active_obj

        # clear object's collection so it will be able to have it's own
        tool.Blender.get_object_bim_props(new_obj).collection = None
        # copy the actual class
        new = bonsai.core.root.copy_class(tool.Ifc, tool.Collector, tool.Geometry, tool.Root, obj=new_obj)

        # clean up the orphaned mesh with ifc id of the original object to avoid confusion
        # IfcGridAxis keeps the same mesh data (it's pointing to ifc id 0, so it's not a problem)
        if new and temp_data and not new.is_a("IfcGridAxis"):
            if new.is_a("IfcRelSpaceBoundary"):
                surface = new.ConnectionGeometry.SurfaceOnRelatingElement
                temp_data.name = f"0/{surface.id()}"
                tool.Ifc.link(surface, temp_data)
            else:
                tool.Blender.remove_data_block(temp_data)

        if new:
            # TODO: handle array data for other cases of duplication
            array_data = arrays_to_duplicate.get(obj, None)
            tool.Model.handle_array_on_copied_element(new, array_data)
            if array_data:
                for child in tool.Array.get_all_children_objects(new):
                    child.select_set(True)

            # TODO: add new array children to recreate their decomposition too
            old_to_new.setdefault(element, []).append(new)
            if new.is_a("IfcRelSpaceBoundary"):
                tool.Boundary.decorate_boundary(new_obj)
            # Slab-trim booleans (from extend_walls_to_underside) belong to
            # the source wall's connection, not the copy. Strip them so the
            # duplicate reverts to its pre-clip extrusion — mirrors the way
            # filling rels are dropped while manual booleans persist on copy.
            # Reload the body when something was stripped so the viewport
            # immediately shows the unclipped geometry; otherwise the user
            # sees a stale mesh until they Shift+G, which is easy to miss.
            if new.is_a("IfcWall"):
                if tool.Model.strip_underside_booleans(new):
                    tool.Model.reload_body_representation(new_obj)
                # HasOpenings rels don't follow object duplication, so
                # the duplicate's body must rebuild to match its current
                # opening set.
                else:
                    tool.Model.regenerate_wall(new_obj)

        return new_active_obj

    @classmethod
    def _recalculate_walls_with_new_connections(
        cls, old_to_new: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]]
    ) -> None:
        """Recalculate new IfcWall duplicates that just received an
        ``IfcRelConnectsPathElements``. The in-loop ``regenerate_wall`` runs
        before ``recreate_connections``, so wall body geometry doesn't reflect
        the junction until this second pass."""
        walls_to_recalc: list[bpy.types.Object] = []
        for new_list in old_to_new.values():
            for new_entity in new_list:
                if not new_entity.is_a("IfcWall"):
                    continue
                if not (getattr(new_entity, "ConnectedTo", None) or getattr(new_entity, "ConnectedFrom", None)):
                    continue
                new_obj = tool.Ifc.get_object(new_entity)
                if new_obj is not None:
                    walls_to_recalc.append(new_obj)
        if walls_to_recalc:
            tool.Model.recalculate_walls(walls_to_recalc)

    @classmethod
    def duplicate_ifc_item(cls, obj: bpy.types.Object) -> None:
        props = tool.Geometry.get_geometry_props()
        item = tool.Geometry.get_active_representation(obj)
        assert item
        new_item = ifcopenshell.util.element.copy_deep(tool.Ifc.get(), item)
        new_obj = obj.copy()
        assert tool.Geometry.has_mesh_properties(obj.data)
        temp_data = obj.data.copy()
        new_obj.data = temp_data
        tool.Ifc.link(new_item, temp_data)
        tool.Geometry.name_item_object(obj, item)
        props.add_item_object(new_obj, new_item)

        for collection in obj.users_collection:
            collection.objects.link(new_obj)

        assert (rep_obj := props.representation_obj)
        representation = tool.Geometry.get_active_representation(rep_obj)
        assert representation
        representation = ifcopenshell.util.representation.resolve_representation(representation)
        representation.Items = list(representation.Items) + [new_item]

        tool.Geometry.reload_representation(rep_obj)

        obj.select_set(False)
        tool.Root.reload_item_decorator()

    @classmethod
    def process_arrays_for_duplication(
        cls, objects_to_duplicate: Iterable[bpy.types.Object]
    ) -> tuple[dict[bpy.types.Object, Any], set[ifcopenshell.entity_instance]]:
        """ "Process arrays for currently selected objects.

        :return: A tuple of two elements:\n
            - dictionary of objects and their array data. Those objects are safe to duplicate and regenerate arrays using the data.\n
            - set of array children objects. Those objects can be ignored during duplication, they will be recreated automatically
            when arrays are regenerated for objects from the dictionary.
        """
        selected_objects = set(objects_to_duplicate)
        array_parents = set()
        arrays_to_create: dict[bpy.types.Object, Any] = dict()
        array_children: set[ifcopenshell.entity_instance] = set()  # will be ignored during the duplication

        for obj in objects_to_duplicate:
            element = tool.Ifc.get_entity(obj)
            if not element:
                continue
            pset = ifcopenshell.util.element.get_pset(element, "BBIM_Array")
            if not pset:
                continue
            try:
                array_parents.add(tool.Ifc.get().by_guid(pset["Parent"]))
            except RuntimeError:
                continue

        for array_parent in array_parents:
            array_parent_obj = tool.Ifc.get_object(array_parent)
            if array_parent_obj not in selected_objects:
                continue

            array_data = []
            for modifier_data in tool.Array.get_modifiers_data(array_parent):
                children = set(tool.Array.get_children_objects(modifier_data))
                if children.issubset(selected_objects):
                    modifier_data["children"] = []
                    array_data.append(modifier_data)
                    array_children.update(children)
                else:
                    break  # allows to duplicate only n first layers of an array

            if array_data:
                arrays_to_create[array_parent_obj] = array_data

        return arrays_to_create, array_children

    @classmethod
    def remove_old_connections(cls, old_to_new):
        single_obj = False
        if len(old_to_new) == 1:
            single_obj = True

        for new in old_to_new.values():
            if not hasattr(new[0], "ConnectedTo"):
                continue
            for connection in new[0].ConnectedTo:
                entity = connection.RelatedElement
                if entity in old_to_new.keys() or single_obj:
                    cls.remove_connection(connection)
            for connection in new[0].ConnectedFrom:
                entity = connection.RelatingElement
                if entity in old_to_new.keys() or single_obj:
                    cls.remove_connection(connection)

    @classmethod
    def remove_linked_aggregate_data(cls, old_to_new):
        ifc_file = tool.Ifc.get()
        for old, new in old_to_new.items():
            pset = ifcopenshell.util.element.get_pset(new[0], "BBIM_Linked_Aggregate")
            if pset:
                pset = tool.Ifc.get().by_id(pset["id"])
                ifcopenshell.api.pset.remove_pset(tool.Ifc.get(), product=new[0], pset=pset)

            if new[0].is_a("IfcElementAssembly"):
                linked_aggregate_group = [
                    r.RelatingGroup
                    for r in getattr(new[0], "HasAssignments", []) or []
                    if r.is_a("IfcRelAssignsToGroup")
                    if "BBIM_Linked_Aggregate" in r.RelatingGroup.Name
                ]
                if linked_aggregate_group:
                    ifcopenshell.api.group.unassign_group(ifc_file, group=linked_aggregate_group[0], products=[new[0]])

    @classmethod
    def name_item_object(cls, obj: bpy.types.Object, item: ifcopenshell.entity_instance) -> None:
        assert (data := obj.data)
        obj.name = data.name = f"Item/{item.is_a()}/{item.id()}"

    @classmethod
    def get_selected_objects_with_representations(cls) -> set[bpy.types.Object]:
        objects: set[bpy.types.Object] = set()
        props = tool.Geometry.get_geometry_props()
        for obj in tool.Blender.get_selected_objects():
            if not obj.data:
                continue
            if not tool.Ifc.get_entity(obj):
                if tool.Geometry.is_representation_item(obj):
                    assert (obj := props.representation_obj)
                    objects.add(obj)
                    continue
                continue
            objects.add(obj)
        return objects

    @classmethod
    def ensure_annotation_vertex_order(cls, obj: bpy.types.Object) -> None:
        """
        Ensure vertices form a continuous path from start to end.
        Uses the original first vertex position as a reference point.
        """
        mesh = obj.data
        if not isinstance(mesh, bpy.types.Mesh):
            return

        # Get the original first vertex position from custom properties
        if "bonsai_first_vert_co" in mesh:
            original_first_co = Vector(mesh["bonsai_first_vert_co"])
        else:
            # Store it for next time
            if mesh.vertices:
                original_first_co = Vector(mesh.vertices[0].co)
                mesh["bonsai_first_vert_co"] = original_first_co[:]
            else:
                return

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()

        if len(bm.verts) == 0:
            bm.free()
            return

        # Find endpoints (vertices with only one connected edge)
        endpoints = [v for v in bm.verts if len(v.link_edges) == 1]

        # Choose the endpoint closest to the original first vertex position
        if len(endpoints) == 0:
            # Closed loop - pick any vertex as start
            start_vert = bm.verts[0]
        elif len(endpoints) == 1:
            # Single endpoint
            start_vert = endpoints[0]
        else:
            # Choose endpoint closest to where the original first vertex was
            start_vert = min(endpoints, key=lambda v: (v.co - original_first_co).length)

        # Build ordered vertex list by following edges
        ordered_verts = [start_vert]
        current_vert = start_vert
        visited_edges = set()

        while True:
            # Find next unvisited edge
            next_edge = None
            for edge in current_vert.link_edges:
                if edge not in visited_edges:
                    next_edge = edge
                    break

            if not next_edge:
                break

            visited_edges.add(next_edge)
            next_vert = next_edge.other_vert(current_vert)

            # Avoid going back on ourselves
            if next_vert not in ordered_verts:
                ordered_verts.append(next_vert)

            current_vert = next_vert

        # Store vertex coordinates in the correct order
        new_verts_co = [v.co.copy() for v in ordered_verts]

        # Update the stored first vertex position to the new first vertex
        mesh["bonsai_first_vert_co"] = new_verts_co[0][:]

        # Clear and rebuild mesh with correct vertex order
        bm.clear()

        # Create new vertices in order
        new_verts = [bm.verts.new(co) for co in new_verts_co]
        bm.verts.ensure_lookup_table()

        # Create edges connecting consecutive vertices
        for i in range(len(new_verts) - 1):
            bm.edges.new([new_verts[i], new_verts[i + 1]])

        # Write back to mesh
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
