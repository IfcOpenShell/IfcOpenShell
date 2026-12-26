# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026 Ryan Schultz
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

# This file was generated with the assistance of an AI coding tool.

"""Demolition infills: the piece of an existing host that a new opening removes (#7472).

An infill is an element of the host's class, filling one opening of the host, with the
status EXISTING and DEMOLISH. Its body is the opening's solid intersected with the host's
uncut body, so a demolition plan can show the removed piece in the hole. It is placed
relative to the host and assigned to it with IfcRelAssignsToProduct, and BBIM_Demolition_Infill
records which opening it fills. Bonsai recuts a host whenever its openings change, and the
infills are rebuilt then, or removed with their opening.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from typing import Optional

import bpy
import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import numpy as np

import bonsai.core.geometry
import bonsai.tool as tool

PSET_NAME = "BBIM_Demolition_Infill"
STATUSES = ["EXISTING", "DEMOLISH"]


def get_host(opening: ifcopenshell.entity_instance) -> Optional[ifcopenshell.entity_instance]:
    if rels := getattr(opening, "VoidsElements", None):
        return rels[0].RelatingBuildingElement


def get_data(infill: ifcopenshell.entity_instance) -> dict:
    if data := ifcopenshell.util.element.get_pset(infill, PSET_NAME, "Data"):
        return json.loads(data)
    return {}


def set_data(infill: ifcopenshell.entity_instance, data: dict) -> None:
    ifc_file = tool.Ifc.get()
    if pset := ifcopenshell.util.element.get_pset(infill, PSET_NAME):
        pset = ifc_file.by_id(pset["id"])
    else:
        pset = ifcopenshell.api.pset.add_pset(ifc_file, product=infill, name=PSET_NAME)
    ifcopenshell.api.pset.edit_pset(ifc_file, pset=pset, properties={"Data": json.dumps(data)})


def get_opening_guid(infill: ifcopenshell.entity_instance) -> Optional[str]:
    return get_data(infill).get("opening")


def get_signature(host: ifcopenshell.entity_instance, opening: ifcopenshell.entity_instance) -> str:
    """A hash of what an infill is built from: both bodies and where the opening sits on the
    host, so an infill is only rebuilt when one of them changed, not on every reload."""
    ifc_file = tool.Ifc.get()
    parts = [str(e) for body in (get_body(host), get_body(opening)) if body for e in ifc_file.traverse(body)]
    host_matrix = ifcopenshell.util.placement.get_placement(host.ObjectPlacement)
    opening_matrix = ifcopenshell.util.placement.get_placement(opening.ObjectPlacement)
    parts.append(str(np.round(np.linalg.inv(host_matrix) @ opening_matrix, 6).tolist()))
    return hashlib.sha1("\n".join(parts).encode()).hexdigest()


def get_host_infills(host: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
    return [
        infill
        for rel in getattr(host, "ReferencedBy", ())
        if rel.is_a("IfcRelAssignsToProduct")
        for infill in rel.RelatedObjects
        if get_opening_guid(infill)
    ]


def get_infill(opening: ifcopenshell.entity_instance) -> Optional[ifcopenshell.entity_instance]:
    if host := get_host(opening):
        return next((i for i in get_host_infills(host) if get_opening_guid(i) == opening.GlobalId), None)


def has_infill(opening: ifcopenshell.entity_instance) -> bool:
    return get_infill(opening) is not None


def get_body(element: ifcopenshell.entity_instance) -> Optional[ifcopenshell.entity_instance]:
    return ifcopenshell.util.representation.get_representation(element, "Model", "Body", "MODEL_VIEW")


def create_axis2placement(ifc_file: ifcopenshell.file, matrix: np.ndarray) -> ifcopenshell.entity_instance:
    return ifc_file.createIfcAxis2Placement3D(
        ifc_file.createIfcCartesianPoint([float(o) for o in matrix[:3, 3]]),
        ifc_file.createIfcDirection([float(o) for o in matrix[:3, 2]]),
        ifc_file.createIfcDirection([float(o) for o in matrix[:3, 0]]),
    )


def copy_operand(
    ifc_file: ifcopenshell.file, item: ifcopenshell.entity_instance, matrix: np.ndarray
) -> Optional[ifcopenshell.entity_instance]:
    """Copy a solid to use as a boolean operand, transformed by matrix.
    None if it is not a solid this can transform."""
    if np.allclose(matrix, np.eye(4)):
        if any(item.is_a(c) for c in ("IfcBooleanResult", "IfcSolidModel", "IfcCsgPrimitive3D", "IfcHalfSpaceSolid")):
            return ifcopenshell.util.element.copy_deep(ifc_file, item)
        if item.is_a("IfcTessellatedFaceSet"):
            return ifcopenshell.util.element.copy_deep(ifc_file, item)
        return None
    if item.is_a("IfcTessellatedFaceSet"):
        copy = ifcopenshell.util.element.copy_deep(ifc_file, item)
        points = np.array(item.Coordinates.CoordList, dtype=float)
        points = (matrix[:3, :3] @ points.T).T + matrix[:3, 3]
        copy.Coordinates = ifc_file.createIfcCartesianPointList3D(points.tolist())
        return copy
    is_rigid = np.allclose(np.linalg.norm(matrix[:3, :3], axis=0), 1.0)
    if is_rigid and (item.is_a("IfcSweptAreaSolid") or item.is_a("IfcCsgPrimitive3D")):
        position = ifcopenshell.util.placement.get_placement(item.Position)
        copy = ifcopenshell.util.element.copy_deep(ifc_file, item)
        copy.Position = create_axis2placement(ifc_file, matrix @ position)
        return copy
    return None


def get_solids(
    items: Iterable[ifcopenshell.entity_instance], matrix: np.ndarray
) -> Iterable[tuple[ifcopenshell.entity_instance, np.ndarray]]:
    """Yield each item with its matrix, looking through mapped items, e.g. a window's opening."""
    for item in items:
        if item.is_a("IfcMappedItem"):
            mapping = ifcopenshell.util.placement.get_mappeditem_transformation(item)
            yield from get_solids(item.MappingSource.MappedRepresentation.Items, matrix @ mapping)
        else:
            yield item, matrix


def union(ifc_file: ifcopenshell.file, operands: list[ifcopenshell.entity_instance]) -> ifcopenshell.entity_instance:
    result = operands[0]
    for operand in operands[1:]:
        result = ifc_file.createIfcBooleanResult("UNION", result, operand)
    return result


def create_infill_representation(
    host: ifcopenshell.entity_instance, opening: ifcopenshell.entity_instance
) -> Optional[ifcopenshell.entity_instance]:
    """Return a new Body representation, in the host's coordinates, of the opening's solid
    intersected with the host's body. None if either solid is unsupported."""
    ifc_file = tool.Ifc.get()
    context = ifcopenshell.util.representation.get_context(ifc_file, "Model", "Body", "MODEL_VIEW")
    host_body, opening_body = get_body(host), get_body(opening)
    if not context or not host_body or not opening_body:
        return None
    host_matrix = ifcopenshell.util.placement.get_placement(host.ObjectPlacement)
    opening_matrix = ifcopenshell.util.placement.get_placement(opening.ObjectPlacement)
    to_host = np.linalg.inv(host_matrix) @ opening_matrix

    host_operands = [copy_operand(ifc_file, i, m) for i, m in get_solids(host_body.Items, np.eye(4))]
    opening_operands = [copy_operand(ifc_file, i, m) for i, m in get_solids(opening_body.Items, to_host)]
    if not host_operands or None in host_operands or not opening_operands or None in opening_operands:
        for operand in host_operands + opening_operands:
            if operand:
                ifcopenshell.util.element.remove_deep2(ifc_file, operand)
        return None
    result = ifc_file.createIfcBooleanResult(
        "INTERSECTION", union(ifc_file, host_operands), union(ifc_file, opening_operands)
    )
    return ifc_file.createIfcShapeRepresentation(context, "Body", "CSG", [result])


def get_infill_class(host: ifcopenshell.entity_instance) -> str:
    ifc_class = host.is_a()
    for suffix in ("StandardCase", "ElementedCase"):
        ifc_class = ifc_class.removesuffix(suffix)
    return ifc_class


def assign_host_material(infill: ifcopenshell.entity_instance, host: ifcopenshell.entity_instance) -> None:
    ifc_file = tool.Ifc.get()
    host_type = ifcopenshell.util.element.get_type(host)
    if host_type and not getattr(host_type, "RepresentationMaps", None):
        ifcopenshell.api.type.assign_type(ifc_file, related_objects=[infill], relating_type=host_type)
    elif material := ifcopenshell.util.element.get_material(host, should_skip_usage=True):
        if material.is_a("IfcMaterialLayerSet"):
            ifcopenshell.api.material.assign_material(
                ifc_file, products=[infill], type="IfcMaterialLayerSetUsage", material=material
            )
        else:
            ifcopenshell.api.material.assign_material(ifc_file, products=[infill], material=material)
    host_usage = ifcopenshell.util.element.get_material(host)
    infill_usage = ifcopenshell.util.element.get_material(infill)
    if (
        host_usage
        and infill_usage
        and host_usage.is_a("IfcMaterialLayerSetUsage")
        and infill_usage.is_a("IfcMaterialLayerSetUsage")
        and host_usage != infill_usage
    ):
        for attribute in ("LayerSetDirection", "DirectionSense", "OffsetFromReferenceLine"):
            setattr(infill_usage, attribute, getattr(host_usage, attribute))


def add_infill(opening: ifcopenshell.entity_instance, is_auto: bool = False) -> Optional[ifcopenshell.entity_instance]:
    """Add a demolition infill to an opening, with its Blender object. Returns the existing
    infill if there is one, or None if the opening has no host or unsupported geometry.

    :param is_auto: Added by the automatic rules, which may remove it again. Otherwise it is
        added by hand, which also lifts an opt-out of the automatic rules for the opening."""
    if existing := get_infill(opening):
        return existing
    if not is_auto and get_data(opening).get("suppressed"):
        set_data(opening, {})
    if not (host := get_host(opening)) or not (representation := create_infill_representation(host, opening)):
        return None
    ifc_file = tool.Ifc.get()
    infill = ifcopenshell.api.root.create_entity(
        ifc_file, ifc_class=get_infill_class(host), name=f"{host.Name or 'Unnamed'} Demolition Infill"
    )
    if container := ifcopenshell.util.element.get_container(host):
        ifcopenshell.api.spatial.assign_container(ifc_file, products=[infill], relating_structure=container)
    # Placed relative to the host, so the infill moves with it and shares its coordinates.
    # Set after the container, whose assignment would place it relative to the container.
    identity = create_axis2placement(ifc_file, np.eye(4))
    infill.ObjectPlacement = ifc_file.createIfcLocalPlacement(host.ObjectPlacement, identity)
    ifcopenshell.api.geometry.assign_representation(ifc_file, product=infill, representation=representation)
    assign_host_material(infill, host)

    data = {"opening": opening.GlobalId, "signature": get_signature(host, opening)}
    set_data(infill, data | ({"auto": True} if is_auto else {}))
    # A new element has no status pset of its own yet; one inherited from the type is left alone.
    if get_status_source() == "EPSET":
        status_pset_name = "EPset_Status"
    else:
        status_pset_name = f"Pset_{get_infill_class(host).removeprefix('Ifc')}Common"
    status_pset = ifcopenshell.api.pset.add_pset(ifc_file, product=infill, name=status_pset_name)
    ifcopenshell.api.pset.edit_pset(ifc_file, pset=status_pset, properties={"Status": STATUSES})

    rel = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcRelAssignsToProduct")
    rel.RelatingProduct = host
    rel.RelatedObjects = [infill]

    load_infill_object(infill)
    return infill


def load_infill_object(infill: ifcopenshell.entity_instance) -> None:
    import bonsai.bim.import_ifc as import_ifc

    settings = import_ifc.IfcImportSettings.factory()
    importer = import_ifc.IfcImporter(settings)
    importer.file = tool.Ifc.get()
    importer.calculate_unit_scale()
    importer.process_context_filter()
    importer.material_creator.load_existing_materials()
    importer.create_generic_elements({infill})
    for obj in importer.added_data.values():
        if isinstance(obj, bpy.types.Object):
            tool.Collector.assign(obj, should_clean_users_collection=False)


def remove_infill(infill: ifcopenshell.entity_instance) -> None:
    if obj := tool.Ifc.get_object(infill):
        tool.Geometry.delete_ifc_object(obj)
    else:
        ifcopenshell.api.root.remove_product(tool.Ifc.get(), product=infill)


def update_infill(infill: ifcopenshell.entity_instance, host: ifcopenshell.entity_instance) -> None:
    """Rebuild an infill's body from its opening and host, or remove it if its opening is gone."""
    ifc_file = tool.Ifc.get()
    try:
        opening = ifc_file.by_guid(get_opening_guid(infill))
    except RuntimeError:
        opening = None
    if not opening or get_host(opening) != host:
        remove_infill(infill)
        return
    data = get_data(infill)
    if data.get("signature") == (signature := get_signature(host, opening)):
        if not tool.Ifc.get_object(infill):
            load_infill_object(infill)
        return
    if not (representation := create_infill_representation(host, opening)):
        return
    # An infill has only this body; anything else, e.g. an axis a wall tool added, goes too.
    for old in list(infill.Representation.Representations if infill.Representation else ()):
        ifcopenshell.api.geometry.unassign_representation(ifc_file, product=infill, representation=old)
        ifcopenshell.api.geometry.remove_representation(ifc_file, representation=old)
    ifcopenshell.api.geometry.assign_representation(ifc_file, product=infill, representation=representation)
    set_data(infill, data | {"signature": signature})
    if obj := tool.Ifc.get_object(infill):
        bonsai.core.geometry.switch_representation(tool.Ifc, tool.Geometry, obj=obj, representation=representation)
        placement = ifcopenshell.util.placement.get_placement(infill.ObjectPlacement, should_return_si=True)
        obj.matrix_world = tool.Loader.apply_blender_offset_to_matrix_world(obj, placement)
        tool.Geometry.record_object_position(obj)
    else:
        load_infill_object(infill)


def update_host_infills(host: ifcopenshell.entity_instance) -> None:
    """Rebuild the infills of a host whose openings may have changed, after adding or
    removing automatic ones if those are enabled."""
    if host.is_a("IfcTypeObject"):
        return
    if is_auto_enabled():
        for rel in list(getattr(host, "HasOpenings", ())):
            sync_auto_infill(rel.RelatedOpeningElement)
    for infill in get_host_infills(host):
        update_infill(infill, host)


def is_auto_enabled() -> bool:
    return bool(getattr(tool.Blender.get_addon_preferences(), "auto_demolition_infills", False))


def get_status_source() -> str:
    return getattr(tool.Blender.get_addon_preferences(), "demolition_infill_status_pset", "COMMON")


def should_have_infill(opening: ifcopenshell.entity_instance) -> bool:
    """The automatic rule: a new opening in an existing host. An opening with no status of
    its own follows its fillings, e.g. a new window, as the drawing Exclude filter does."""
    if not (host := get_host(opening)) or "EXISTING" not in tool.Sequence.get_element_status(host):
        return False
    if statuses := tool.Sequence.get_element_status(opening):
        return "NEW" in statuses
    fillings = [rel.RelatedBuildingElement for rel in getattr(opening, "HasFillings", ())]
    return bool(fillings) and all("NEW" in tool.Sequence.get_element_status(f) for f in fillings)


def sync_auto_infill(opening: ifcopenshell.entity_instance) -> None:
    """Add an infill the automatic rule wants, unless the opening opted out, or remove one it
    added that the rule no longer wants. Infills added by hand are left alone."""
    infill = get_infill(opening)
    if should_have_infill(opening):
        if not infill and not get_data(opening).get("suppressed"):
            add_infill(opening, is_auto=True)
    elif infill and get_data(infill).get("auto"):
        remove_infill(infill)


def get_related_openings(element: ifcopenshell.entity_instance) -> set[ifcopenshell.entity_instance]:
    """The opening itself, the openings a filling fills, or every opening of a host."""
    openings = set()
    if element.is_a("IfcOpeningElement"):
        openings.add(element)
    openings.update(rel.RelatingOpeningElement for rel in getattr(element, "FillsVoids", ()))
    openings.update(rel.RelatedOpeningElement for rel in getattr(element, "HasOpenings", ()))
    return openings


def sync_auto_infills(elements: Iterable[ifcopenshell.entity_instance]) -> None:
    """Apply the automatic rule to the openings of elements whose status changed."""
    if not is_auto_enabled():
        return
    for opening in {o for element in elements for o in get_related_openings(element)}:
        sync_auto_infill(opening)


def get_selected_openings(context: bpy.types.Context) -> set[ifcopenshell.entity_instance]:
    """Openings of the selected objects: openings themselves, the openings their fillings
    fill, or every opening of a selected host."""
    return {o for obj in context.selected_objects if (e := tool.Ifc.get_entity(obj)) for o in get_related_openings(e)}


class AddDemolitionInfill(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.add_demolition_infill"
    bl_label = "Add Demolition Infill"
    bl_options = {"REGISTER", "UNDO"}
    bl_description = (
        "Fill a new opening with the piece of its host that it removes, as an element with the status "
        "EXISTING and DEMOLISH, for demolition plans. The infill follows the opening when it changes.\n\n"
        "Uses the given opening, or the openings of the selected openings, fillings and hosts"
    )
    opening_id: bpy.props.IntProperty(options={"SKIP_SAVE"})

    def _execute(self, context):
        if self.opening_id:
            openings = {tool.Ifc.get().by_id(self.opening_id)}
        else:
            openings = get_selected_openings(context)
        if not openings:
            self.report({"WARNING"}, "Select an opening, a filling such as a window, or a host with openings")
            return {"CANCELLED"}
        skipped = [o for o in openings if not add_infill(o)]
        if skipped:
            message = f"{len(skipped)} opening(s) skipped: no host, or a shape that can't be intersected"
            self.report({"WARNING"}, message)
        return {"FINISHED"}


class RemoveDemolitionInfill(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.remove_demolition_infill"
    bl_label = "Remove Demolition Infill"
    bl_options = {"REGISTER", "UNDO"}
    bl_description = "Remove the demolition infill of an opening"
    opening_id: bpy.props.IntProperty(options={"SKIP_SAVE"})

    def _execute(self, context):
        opening = tool.Ifc.get().by_id(self.opening_id)
        if infill := get_infill(opening):
            remove_infill(infill)
        if is_auto_enabled() and should_have_infill(opening):
            # Otherwise the automatic rule adds it straight back. Adding one by hand undoes this.
            set_data(opening, {"suppressed": True})
        return {"FINISHED"}


class UpdateDemolitionInfills(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.update_demolition_infills"
    bl_label = "Update Demolition Infills"
    bl_options = {"REGISTER", "UNDO"}
    bl_description = (
        "Apply the automatic demolition infill rule to every opening in the project: add an infill to "
        "each new opening in an existing host, including openings whose infill was removed by hand, and "
        "remove automatic ones that no longer apply. Then rebuild every infill from its opening"
    )

    def _execute(self, context):
        ifc_file = tool.Ifc.get()
        for opening in ifc_file.by_type("IfcOpeningElement"):
            if get_data(opening).get("suppressed"):
                set_data(opening, {})
            sync_auto_infill(opening)
        hosts = {host for opening in ifc_file.by_type("IfcOpeningElement") if (host := get_host(opening))}
        for host in hosts:
            for infill in get_host_infills(host):
                update_infill(infill, host)
        return {"FINISHED"}
