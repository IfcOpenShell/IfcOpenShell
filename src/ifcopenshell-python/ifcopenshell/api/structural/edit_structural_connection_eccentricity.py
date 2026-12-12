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
#
# This file was generated with the assistance of an AI coding tool.

from collections.abc import Sequence
from typing import Optional

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.util.element


def edit_structural_connection_eccentricity(
    file: ifcopenshell.file,
    relation: ifcopenshell.entity_instance,
    eccentricity: Optional[Sequence[float]] = None,
) -> ifcopenshell.entity_instance:
    """Sets, updates, or removes the point eccentricity on a structural member connection

    When ``eccentricity`` is a 3-element ``(dx, dy, dz)`` sequence (in the
    member's local axes), a plain ``IfcRelConnectsStructuralMember`` is
    replaced by an ``IfcRelConnectsWithEccentricity`` carrying an
    ``IfcConnectionPointEccentricity`` while preserving its ``GlobalId``,
    ``AppliedCondition``, and all other attributes.

    When ``eccentricity`` is ``None``, an ``IfcRelConnectsWithEccentricity`` is
    downgraded back to a plain ``IfcRelConnectsStructuralMember`` (preserving
    ``GlobalId``, ``AppliedCondition``, and all other attributes) and its
    unreferenced ``ConnectionConstraint`` is removed.

    :param relation: The ``IfcRelConnectsStructuralMember`` (or
        ``IfcRelConnectsWithEccentricity``) relationship to edit.
    :param eccentricity: Optional ``(dx, dy, dz)`` eccentricity vector in
        project length units, or ``None`` to remove eccentricity.
    :raises ValueError: If ``relation`` is not an
        ``IfcRelConnectsStructuralMember``, if ``eccentricity`` does not have
        3 components, or if ``RelatedStructuralConnection`` is not an
        ``IfcStructuralPointConnection``.
    :return: The resulting ``IfcRelConnectsStructuralMember`` or
        ``IfcRelConnectsWithEccentricity`` entity.
    """
    if not relation.is_a("IfcRelConnectsStructuralMember"):
        raise ValueError(f"Expected IfcRelConnectsStructuralMember, got {relation.is_a()}")

    if eccentricity is None:
        if not relation.is_a("IfcRelConnectsWithEccentricity"):
            return relation
        constraint = relation.ConnectionConstraint
        new_rel = file.create_entity(
            "IfcRelConnectsStructuralMember",
            GlobalId=relation.GlobalId,
            OwnerHistory=relation.OwnerHistory,
            Name=relation.Name,
            Description=relation.Description,
            RelatingStructuralMember=relation.RelatingStructuralMember,
            RelatedStructuralConnection=relation.RelatedStructuralConnection,
            AppliedCondition=relation.AppliedCondition,
            AdditionalConditions=relation.AdditionalConditions,
            SupportedLength=relation.SupportedLength,
            ConditionCoordinateSystem=relation.ConditionCoordinateSystem,
        )
        file.remove(relation)
        if constraint and file.get_total_inverses(constraint) == 0:
            ifcopenshell.util.element.remove_deep2(file, constraint)
        ifcopenshell.api.owner.update_owner_history(file, element=new_rel)
        return new_rel

    if len(eccentricity) != 3:
        raise ValueError(f"Expected 3 eccentricity values (dx, dy, dz), got {len(eccentricity)}")

    connection = relation.RelatedStructuralConnection
    if not connection or not connection.is_a("IfcStructuralPointConnection"):
        raise ValueError(
            "Point connection eccentricity is only supported for IfcStructuralPointConnection, "
            f"got {connection.is_a() if connection else None}"
        )

    dx, dy, dz = (float(v) for v in eccentricity)

    if relation.is_a("IfcRelConnectsWithEccentricity"):
        constraint = relation.ConnectionConstraint
        if constraint and constraint.is_a("IfcConnectionPointEccentricity"):
            constraint.EccentricityInX = dx
            constraint.EccentricityInY = dy
            constraint.EccentricityInZ = dz
        else:
            old_constraint = constraint
            relation.ConnectionConstraint = file.create_entity(
                "IfcConnectionPointEccentricity",
                PointOnRelatingElement=file.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                EccentricityInX=dx,
                EccentricityInY=dy,
                EccentricityInZ=dz,
            )
            if old_constraint and file.get_total_inverses(old_constraint) == 0:
                ifcopenshell.util.element.remove_deep2(file, old_constraint)
        ifcopenshell.api.owner.update_owner_history(file, element=relation)
        return relation

    constraint = file.create_entity(
        "IfcConnectionPointEccentricity",
        PointOnRelatingElement=file.createIfcCartesianPoint((0.0, 0.0, 0.0)),
        EccentricityInX=dx,
        EccentricityInY=dy,
        EccentricityInZ=dz,
    )
    new_rel = file.create_entity(
        "IfcRelConnectsWithEccentricity",
        GlobalId=relation.GlobalId,
        OwnerHistory=relation.OwnerHistory,
        Name=relation.Name,
        Description=relation.Description,
        RelatingStructuralMember=relation.RelatingStructuralMember,
        RelatedStructuralConnection=relation.RelatedStructuralConnection,
        AppliedCondition=relation.AppliedCondition,
        AdditionalConditions=relation.AdditionalConditions,
        SupportedLength=relation.SupportedLength,
        ConditionCoordinateSystem=relation.ConditionCoordinateSystem,
        ConnectionConstraint=constraint,
    )
    file.remove(relation)
    ifcopenshell.api.owner.update_owner_history(file, element=new_rel)
    return new_rel
