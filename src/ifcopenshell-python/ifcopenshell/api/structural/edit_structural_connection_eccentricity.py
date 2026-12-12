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

import math
from collections.abc import Sequence
from typing import Optional

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.util.element
import ifcopenshell.util.placement


def _get_topology_vertices(element: ifcopenshell.entity_instance) -> list[tuple[float, float, float]]:
    """Return all IfcVertexPoint coordinates found in an element's topology representation (in its local coordinates)."""
    vertices: list[tuple[float, float, float]] = []
    rep = getattr(element, "Representation", None)
    if not rep:
        return vertices
    for representation in rep.Representations or ():
        if not representation.is_a("IfcTopologyRepresentation"):
            continue
        for item in representation.Items or ():
            if item.is_a("IfcVertexPoint") and item.VertexGeometry.is_a("IfcCartesianPoint"):
                coords = tuple(float(c) for c in item.VertexGeometry.Coordinates)
                vertices.append((coords + (0.0, 0.0, 0.0))[:3])
            elif item.is_a("IfcEdge"):
                for v in (item.EdgeStart, item.EdgeEnd):
                    if v and v.is_a("IfcVertexPoint") and v.VertexGeometry.is_a("IfcCartesianPoint"):
                        coords = tuple(float(c) for c in v.VertexGeometry.Coordinates)
                        vertices.append((coords + (0.0, 0.0, 0.0))[:3])
    return vertices


def _infer_point_on_relating_element(
    member: ifcopenshell.entity_instance,
    connection: ifcopenshell.entity_instance,
) -> tuple[float, float, float]:
    """Infer PointOnRelatingElement in the member's local coordinates from the member vertex nearest the connection."""
    member_verts = _get_topology_vertices(member)
    if not member_verts:
        return (0.0, 0.0, 0.0)
    conn_verts = _get_topology_vertices(connection)
    conn_local = conn_verts[0] if conn_verts else (0.0, 0.0, 0.0)

    # Transform connection point into world coordinates, then compare against member vertices in world coordinates.
    if getattr(connection, "ObjectPlacement", None):
        cm = ifcopenshell.util.placement.get_local_placement(connection.ObjectPlacement)
        cx = cm[0][0] * conn_local[0] + cm[0][1] * conn_local[1] + cm[0][2] * conn_local[2] + cm[0][3]
        cy = cm[1][0] * conn_local[0] + cm[1][1] * conn_local[1] + cm[1][2] * conn_local[2] + cm[1][3]
        cz = cm[2][0] * conn_local[0] + cm[2][1] * conn_local[1] + cm[2][2] * conn_local[2] + cm[2][3]
    else:
        cx, cy, cz = conn_local

    mm = (
        ifcopenshell.util.placement.get_local_placement(member.ObjectPlacement)
        if getattr(member, "ObjectPlacement", None)
        else None
    )

    best_local = member_verts[0]
    best_dist = math.inf
    for vx, vy, vz in member_verts:
        if mm is not None:
            wx = mm[0][0] * vx + mm[0][1] * vy + mm[0][2] * vz + mm[0][3]
            wy = mm[1][0] * vx + mm[1][1] * vy + mm[1][2] * vz + mm[1][3]
            wz = mm[2][0] * vx + mm[2][1] * vy + mm[2][2] * vz + mm[2][3]
        else:
            wx, wy, wz = vx, vy, vz
        dist = (wx - cx) ** 2 + (wy - cy) ** 2 + (wz - cz) ** 2
        if dist < best_dist:
            best_dist = dist
            best_local = (vx, vy, vz)
    return best_local


def _create_connection_point(
    file: ifcopenshell.file, coords: tuple[float, float, float]
) -> ifcopenshell.entity_instance:
    """Create an IfcPointOrVertexPoint: IfcVertexPoint in IFC4+ (per IFC4 use definition), IfcCartesianPoint in IFC2X3."""
    point = file.createIfcCartesianPoint(coords)
    if file.schema != "IFC2X3":
        return file.create_entity("IfcVertexPoint", VertexGeometry=point)
    return point


def edit_structural_connection_eccentricity(
    file: ifcopenshell.file,
    relation: ifcopenshell.entity_instance,
    eccentricity: Optional[Sequence[float]] = None,
    point_on_relating_element: Optional[Sequence[float]] = None,
    point_on_related_element: Optional[Sequence[float]] = None,
) -> ifcopenshell.entity_instance:
    """Sets, updates, or removes the point eccentricity on a structural member connection

    When ``eccentricity`` is a 3-element ``(dx, dy, dz)`` sequence (in the
    member's local axes), a plain ``IfcRelConnectsStructuralMember`` is
    replaced by an ``IfcRelConnectsWithEccentricity`` carrying an
    ``IfcConnectionPointEccentricity`` while preserving its ``GlobalId``,
    ``AppliedCondition``, and all other attributes. In IFC4+, both
    ``PointOnRelatingElement`` and ``PointOnRelatedElement`` are written as
    ``IfcVertexPoint`` instances per the IFC4 use definition.

    When ``eccentricity`` is ``None``, an ``IfcRelConnectsWithEccentricity`` is
    downgraded back to a plain ``IfcRelConnectsStructuralMember`` (preserving
    ``GlobalId``, ``AppliedCondition``, and all other attributes) and its
    unreferenced ``ConnectionConstraint`` is removed.

    :param relation: The ``IfcRelConnectsStructuralMember`` (or
        ``IfcRelConnectsWithEccentricity``) relationship to edit.
    :param eccentricity: Optional ``(dx, dy, dz)`` eccentricity vector in
        project length units, or ``None`` to remove eccentricity.
    :param point_on_relating_element: Optional ``(x, y, z)`` point on the
        member (in its local coordinates). If omitted, inferred from the
        member vertex nearest the connection (or ``(0, 0, 0)`` if the member
        has no topology vertices).
    :param point_on_related_element: Optional ``(x, y, z)`` point on the
        connection (in its local coordinates). If omitted, inferred from the
        connection's topology vertex (or ``(0, 0, 0)``).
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
    member = relation.RelatingStructuralMember

    def _make_constraint() -> ifcopenshell.entity_instance:
        rel_pt = (
            tuple(float(v) for v in point_on_relating_element)
            if point_on_relating_element is not None
            else _infer_point_on_relating_element(member, connection)
        )
        conn_verts = _get_topology_vertices(connection)
        conn_pt = (
            tuple(float(v) for v in point_on_related_element)
            if point_on_related_element is not None
            else (conn_verts[0] if conn_verts else (0.0, 0.0, 0.0))
        )
        return file.create_entity(
            "IfcConnectionPointEccentricity",
            PointOnRelatingElement=_create_connection_point(file, rel_pt),
            PointOnRelatedElement=_create_connection_point(file, conn_pt),
            EccentricityInX=dx,
            EccentricityInY=dy,
            EccentricityInZ=dz,
        )

    if relation.is_a("IfcRelConnectsWithEccentricity"):
        constraint = relation.ConnectionConstraint
        if constraint and constraint.is_a("IfcConnectionPointEccentricity"):
            constraint.EccentricityInX = dx
            constraint.EccentricityInY = dy
            constraint.EccentricityInZ = dz
            if point_on_relating_element is not None:
                old_p = constraint.PointOnRelatingElement
                constraint.PointOnRelatingElement = _create_connection_point(
                    file, tuple(float(v) for v in point_on_relating_element)
                )
                if old_p and file.get_total_inverses(old_p) == 0:
                    ifcopenshell.util.element.remove_deep2(file, old_p)
            if point_on_related_element is not None:
                old_p = constraint.PointOnRelatedElement
                constraint.PointOnRelatedElement = _create_connection_point(
                    file, tuple(float(v) for v in point_on_related_element)
                )
                if old_p and file.get_total_inverses(old_p) == 0:
                    ifcopenshell.util.element.remove_deep2(file, old_p)
        else:
            old_constraint = constraint
            relation.ConnectionConstraint = _make_constraint()
            if old_constraint and file.get_total_inverses(old_constraint) == 0:
                ifcopenshell.util.element.remove_deep2(file, old_constraint)
        ifcopenshell.api.owner.update_owner_history(file, element=relation)
        return relation

    constraint = _make_constraint()
    new_rel = file.create_entity(
        "IfcRelConnectsWithEccentricity",
        GlobalId=relation.GlobalId,
        OwnerHistory=relation.OwnerHistory,
        Name=relation.Name,
        Description=relation.Description,
        RelatingStructuralMember=member,
        RelatedStructuralConnection=connection,
        AppliedCondition=relation.AppliedCondition,
        AdditionalConditions=relation.AdditionalConditions,
        SupportedLength=relation.SupportedLength,
        ConditionCoordinateSystem=relation.ConditionCoordinateSystem,
        ConnectionConstraint=constraint,
    )
    file.remove(relation)
    ifcopenshell.api.owner.update_owner_history(file, element=new_rel)
    return new_rel
