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

import numpy as np

import ifcopenshell
import ifcopenshell.api.owner
import ifcopenshell.util.element
import ifcopenshell.util.placement


class ZeroEccentricityError(ValueError):
    """Raised when a member end already coincides with its connection vertex (zero eccentricity offset)."""


def _coords3(point: ifcopenshell.entity_instance) -> tuple[float, float, float]:
    coords = tuple(float(c) for c in point.Coordinates)
    return (coords + (0.0, 0.0, 0.0))[:3]


def _get_curve_member_edge(
    member: ifcopenshell.entity_instance,
) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
    """Return ``(start, end)`` coordinates of the first ``IfcEdge`` in ``member``'s topology representation."""
    rep = getattr(member, "Representation", None)
    if not rep:
        return None
    for representation in rep.Representations or ():
        for item in getattr(representation, "Items", None) or ():
            if (
                item.is_a("IfcEdge")
                and getattr(item, "EdgeStart", None)
                and item.EdgeStart.is_a("IfcVertexPoint")
                and item.EdgeStart.VertexGeometry
                and item.EdgeStart.VertexGeometry.is_a("IfcCartesianPoint")
                and getattr(item, "EdgeEnd", None)
                and item.EdgeEnd.is_a("IfcVertexPoint")
                and item.EdgeEnd.VertexGeometry
                and item.EdgeEnd.VertexGeometry.is_a("IfcCartesianPoint")
            ):
                return (
                    _coords3(item.EdgeStart.VertexGeometry),
                    _coords3(item.EdgeEnd.VertexGeometry),
                )
    return None


def _get_connection_vertex(connection: ifcopenshell.entity_instance) -> tuple[float, float, float] | None:
    """Return the ``IfcVertexPoint`` coordinates of a point connection (in its local coordinates), or ``None``."""
    rep = getattr(connection, "Representation", None)
    if rep:
        for representation in rep.Representations or ():
            for item in getattr(representation, "Items", None) or ():
                if (
                    item.is_a("IfcVertexPoint")
                    and item.VertexGeometry
                    and item.VertexGeometry.is_a("IfcCartesianPoint")
                ):
                    return _coords3(item.VertexGeometry)
    return None


def _get_placement_matrix(element: ifcopenshell.entity_instance) -> np.ndarray:
    placement = getattr(element, "ObjectPlacement", None)
    if placement:
        return np.asarray(ifcopenshell.util.placement.get_placement(placement), dtype=float)
    return np.eye(4, dtype=float)


def _get_curve_member_local_rotation(
    member: ifcopenshell.entity_instance, p0: np.ndarray, p1: np.ndarray
) -> tuple[np.ndarray, float]:
    """Return ``(R_local, length)`` where ``R_local`` columns are the member's ``(x, y, z)`` unit axes."""
    edge_vec = p1 - p0
    length = float(np.linalg.norm(edge_vec))
    if length <= 1e-9:
        return np.eye(3, dtype=float), 0.0
    x_unit = edge_vec / length
    axis_dir = getattr(member, "Axis", None)
    z_ref = np.asarray(axis_dir.DirectionRatios, dtype=float) if axis_dir else None
    if z_ref is not None:
        z_norm = float(np.linalg.norm(z_ref))
        if z_norm <= 1e-9 or float(np.linalg.norm(np.cross(z_ref / z_norm, x_unit))) < 1e-6:
            z_ref = None
    if z_ref is None:
        for candidate in ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)):
            cand = np.asarray(candidate, dtype=float)
            if float(np.linalg.norm(np.cross(cand, x_unit))) >= 1e-6:
                z_ref = cand
                break
    y_unit = np.cross(z_ref, x_unit)
    y_unit /= float(np.linalg.norm(y_unit))
    z_unit = np.cross(x_unit, y_unit)
    return np.column_stack((x_unit, y_unit, z_unit)), length


def _compute_geometry_eccentricity(
    member: ifcopenshell.entity_instance,
    connection: ifcopenshell.entity_instance,
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """Derive ``(point_on_relating, point_on_related, (dx, dy, dz))`` from member and connection geometry.

    ``point_on_relating`` is the member's own end in its local axes: ``(0, 0, 0)``
    for ``EdgeStart`` or ``(L, 0, 0)`` for ``EdgeEnd`` (whichever is nearest the
    connection vertex). ``point_on_related`` is the connection's vertex in the
    connection's local coordinates. ``(dx, dy, dz)`` is the offset vector from
    the connection vertex to the member end (per IFC4 ``IfcConnectionPointEccentricity``)
    expressed in the member's local axes.
    """
    if not member or not member.is_a("IfcStructuralCurveMember"):
        raise ValueError(
            "Point connection eccentricity is only supported for IfcStructuralCurveMember, "
            f"got {member.is_a() if member else None}"
        )

    edge = _get_curve_member_edge(member)
    if edge is None:
        raise ValueError("Relating structural curve member has no IfcEdge topology representation")

    conn_local = _get_connection_vertex(connection)
    if conn_local is None:
        raise ValueError("Related structural point connection has no IfcVertexPoint topology representation")

    conn_mat = _get_placement_matrix(connection)
    conn_world = conn_mat[:3, :3] @ np.asarray(conn_local, dtype=float) + conn_mat[:3, 3]

    member_mat = _get_placement_matrix(member)
    p0 = np.asarray(edge[0], dtype=float)
    p1 = np.asarray(edge[1], dtype=float)
    r_local, length = _get_curve_member_local_rotation(member, p0, p1)
    r_world = member_mat[:3, :3] @ r_local
    w0 = member_mat[:3, :3] @ p0 + member_mat[:3, 3]
    w1 = member_mat[:3, :3] @ p1 + member_mat[:3, 3]
    if float(np.sum((w0 - conn_world) ** 2)) <= float(np.sum((w1 - conn_world) ** 2)):
        point_on_relating = (0.0, 0.0, 0.0)
        end_world = w0
    else:
        point_on_relating = (length, 0.0, 0.0)
        end_world = w1

    offset_world = end_world - conn_world
    if float(np.linalg.norm(offset_world)) <= 1e-6:
        raise ZeroEccentricityError(
            "The member end already coincides with the connection vertex (no eccentricity offset)"
        )

    delta_local = r_world.T @ offset_world
    ecc = tuple(0.0 if abs(float(v)) < 1e-12 else float(v) for v in delta_local)
    return point_on_relating, conn_local, ecc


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
    remove: bool = False,
) -> ifcopenshell.entity_instance:
    """Sets, updates, or removes point eccentricity on a structural member connection from its geometry

    When ``remove`` is ``False`` (default), both connection points and the
    eccentricity vector are derived directly from the geometry of
    ``RelatingStructuralMember`` and ``RelatedStructuralConnection``:

    - ``PointOnRelatingElement`` is the member's nearest end in its local axes,
      ``(0, 0, 0)`` or ``(L, 0, 0)``.
    - ``PointOnRelatedElement`` is the connection's vertex.
    - ``EccentricityInX``, ``EccentricityInY``, ``EccentricityInZ`` are the
      offset components from the connection vertex to the member end in the
      member's local axes.

    A plain ``IfcRelConnectsStructuralMember`` is upgraded to an
    ``IfcRelConnectsWithEccentricity`` carrying an
    ``IfcConnectionPointEccentricity`` while preserving its ``GlobalId``,
    ``AppliedCondition``, and all other attributes. In IFC4+, both points are
    written as ``IfcVertexPoint`` instances per the IFC4 use definition.

    When ``remove`` is ``True``, an ``IfcRelConnectsWithEccentricity`` is
    downgraded back to a plain ``IfcRelConnectsStructuralMember`` (preserving
    ``GlobalId``, ``AppliedCondition``, and all other attributes) and its
    unreferenced ``ConnectionConstraint`` is removed.

    :param relation: The ``IfcRelConnectsStructuralMember`` (or
        ``IfcRelConnectsWithEccentricity``) relationship to edit.
    :param remove: If ``True``, remove eccentricity and downgrade back to
        ``IfcRelConnectsStructuralMember``.
    :raises ValueError: If ``relation`` is not an
        ``IfcRelConnectsStructuralMember``, or if ``RelatedStructuralConnection``
        is not an ``IfcStructuralPointConnection``.
    :return: The resulting ``IfcRelConnectsStructuralMember`` or
        ``IfcRelConnectsWithEccentricity`` entity.
    """
    if not relation.is_a("IfcRelConnectsStructuralMember"):
        raise ValueError(f"Expected IfcRelConnectsStructuralMember, got {relation.is_a()}")

    if remove:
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

    connection = relation.RelatedStructuralConnection
    if not connection or not connection.is_a("IfcStructuralPointConnection"):
        raise ValueError(
            "Point connection eccentricity is only supported for IfcStructuralPointConnection, "
            f"got {connection.is_a() if connection else None}"
        )

    member = relation.RelatingStructuralMember
    rel_pt, conn_pt, (dx, dy, dz) = _compute_geometry_eccentricity(member, connection)

    def _make_constraint() -> ifcopenshell.entity_instance:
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
            old_rel_pt = constraint.PointOnRelatingElement
            old_conn_pt = constraint.PointOnRelatedElement
            constraint.PointOnRelatingElement = _create_connection_point(file, rel_pt)
            constraint.PointOnRelatedElement = _create_connection_point(file, conn_pt)
            constraint.EccentricityInX = dx
            constraint.EccentricityInY = dy
            constraint.EccentricityInZ = dz
            for old_p in (old_rel_pt, old_conn_pt):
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
