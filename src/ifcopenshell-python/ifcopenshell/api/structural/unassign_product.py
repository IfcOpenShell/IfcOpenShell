# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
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
# This file was generated with the assistance of an AI coding tool.

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.util.element


def unassign_product(
    file: ifcopenshell.file,
    relating_product: ifcopenshell.entity_instance,
    related_object: ifcopenshell.entity_instance,
) -> None:
    """Removes the link between a structural member and a building element

    This undoes :func:`assign_product`. If the object was the last one
    assigned to the product, the IfcRelAssignsToProduct relationship is
    removed. If they are not linked this way round, nothing happens.

    :param relating_product: The IfcProduct the object is assigned to,
        typically an IfcStructuralMember.
    :param related_object: The IfcObjectDefinition assigned to it,
        typically a physical building element such as an IfcWall or IfcSlab.
    :return: None

    Example:

    .. code:: python

        wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall")
        member = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcStructuralSurfaceMember")
        ifcopenshell.api.structural.assign_product(model,
            relating_product=member, related_object=wall)
        ifcopenshell.api.structural.unassign_product(model,
            relating_product=member, related_object=wall)
    """
    for rel in related_object.HasAssignments or []:
        if not rel.is_a("IfcRelAssignsToProduct") or rel.RelatingProduct != relating_product:
            continue
        related_objects = [o for o in rel.RelatedObjects if o != related_object]
        if related_objects:
            rel.RelatedObjects = related_objects
            ifcopenshell.api.owner.update_owner_history(file, element=rel)
        else:
            history = rel.OwnerHistory
            file.remove(rel)
            if history:
                ifcopenshell.util.element.remove_deep2(file, history)
