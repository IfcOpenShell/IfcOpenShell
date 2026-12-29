# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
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

from typing import Union

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.guid


def assign_group(
    file: ifcopenshell.file, products: list[ifcopenshell.entity_instance], group: ifcopenshell.entity_instance
) -> Union[ifcopenshell.entity_instance, None]:
    """Assigns products to a group

    If a product is already assigned to the group, it will not be assigned
    twice. The products are added to the group's IfcRelAssignsToGroup, never
    to an IfcRelAssignsToGroupByFactor, whose factor is for what it groups
    already, such as the load cases of a load combination.

    :param products: A list of IfcProduct elements to assign to the group
    :param group: The IfcGroup to assign the products to
    :return: The IfcRelAssignsToGroup relationship
        or `None` if `products` was empty list.

    Example:

    .. code:: python

        group = ifcopenshell.api.group.add_group(model, name="Furniture")
        ifcopenshell.api.group.assign_group(model,
            products=model.by_type("IfcFurniture"), group=group)
    """
    if not products:
        return

    # A factor is for what it groups (load cases in a load combination), not for anything else put in the group.
    plain = [rel for rel in group.IsGroupedBy if rel.is_a() == "IfcRelAssignsToGroup"]
    grouped = {o for rel in group.IsGroupedBy for o in rel.RelatedObjects}
    new_products = [p for p in products if p not in grouped]
    if not new_products:
        return next((rel for rel in group.IsGroupedBy if set(products) & set(rel.RelatedObjects)), None)
    if not plain:
        return file.create_entity(
            "IfcRelAssignsToGroup",
            **{
                "GlobalId": ifcopenshell.guid.new(),
                "OwnerHistory": ifcopenshell.api.owner.create_owner_history(file),
                "RelatedObjects": new_products,
                "RelatingGroup": group,
            },
        )
    rel = plain[0]
    rel.RelatedObjects = list(rel.RelatedObjects) + new_products
    ifcopenshell.api.owner.update_owner_history(file, element=rel)
    return rel
