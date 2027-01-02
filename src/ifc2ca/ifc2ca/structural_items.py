# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

"""The structural items of an analysis model, its members and connections, read from the IFC file in SI units
(units.py): their topology and axes, the conditions of the connections and of the relations that join members to
them, and the check that every item is placed where the model places its items."""

from __future__ import annotations

import logging

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import numpy as np

from .errors import Ifc2CAError, message_name, ref_id
from .geometry import drawn_on_polygon, ring_area, rings
from .member_data import member_material
from .placement import get_placement
from .units import Units

logger = logging.getLogger(__name__)

# How far apart, in metres, a file that gives its coordinates to a millimetre may draw two points that are one.
DRAWN = 2e-3

# The condition of a relation that states none: rigid in every direction of its connection's kind.
FIXED_CONDITIONS = {
    "Vertex": dict(zip(["dx", "dy", "dz", "drx", "dry", "drz"], [True, True, True, True, True, True])),
    "Edge": dict(zip(["dx", "dy", "dz", "drx", "dry", "drz"], [True, True, True, True, True, True])),
    "Face": dict(zip(["dx", "dy", "dz"], [True, True, True])),
}


def graph_context(ifc_file: ifcopenshell.file) -> ifcopenshell.entity_instance | None:
    """The GRAPH_VIEW subcontext of the file's Model context, where IFC puts the items' topology."""
    return ifcopenshell.util.representation.get_context(ifc_file, "Model", "Reference", "GRAPH_VIEW")


def placement_matrix(units: Units, placement: ifcopenshell.entity_instance | None) -> np.ndarray:
    """The matrix of a placement, with its origin in metres."""
    matrix = np.array(get_placement(placement), dtype=float)
    matrix[:3, 3] = units.read(matrix[:3, 3].tolist(), "LENGTHUNIT")
    return matrix


def origin_and_orientation(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The origin of a placement matrix, and its orientation, whose rows are its x, y and z axes."""
    x_axis = np.array([v[0] for v in matrix][:3], dtype=float)
    y_axis = np.array([v[1] for v in matrix][:3], dtype=float)
    z_axis = np.array([v[2] for v in matrix][:3], dtype=float)

    origin = np.array([v[3] for v in matrix][:3], dtype=float)
    orientation = np.array([x_axis, y_axis, z_axis])

    return origin, orientation


def topology_representation(ifc_file: ifcopenshell.file, item: ifcopenshell.entity_instance):
    """An item's topology representation: in the GRAPH_VIEW subcontext, or, as older exports put it, a Vertex, Edge
    or Face representation in the top level Model context."""
    context = graph_context(ifc_file)
    if context is not None:
        representation = ifcopenshell.util.representation.get_representation(item, context)
        if representation is not None:
            return representation
    representations = item.Representation.Representations if item.Representation else []
    topology = [r for r in representations if r.RepresentationType in ("Vertex", "Edge", "Face")]
    if not topology:
        raise Ifc2CAError(f"No topology representation found for {ref_id(item)}")
    return topology[0]


def resolve_mapped_representation(representation: ifcopenshell.entity_instance) -> tuple:
    """The representation that holds a topology's points, and the transformation to apply to them: a mapped
    topology is read from its source representation, with the mapping applied to its points."""
    if representation.RepresentationType != "MappedRepresentation":
        return representation, None
    mapped_item = representation.Items[0]
    source = mapped_item.MappingSource.MappedRepresentation
    if source.RepresentationType not in ("Vertex", "Edge"):
        raise Ifc2CAError(f"Unsupported mapped representation type: {source.RepresentationType!r}")
    return source, ifcopenshell.util.placement.get_mappeditem_transformation(mapped_item)


def face_rings(face: ifcopenshell.entity_instance) -> list[list]:
    """The corners of a face's outline, and then those of each of its openings, in the file's coordinates. IFC gives
    the bounds of a face in no order: the outline is the one around the largest area."""
    bounds = [corners for corners in (_loop_corners(bound.Bound) for bound in face.Bounds) if corners]
    if not bounds:
        raise Ifc2CAError(f"{ref_id(face).replace('|', ' #')}: its bounds have no corners")
    return sorted(bounds, key=ring_area, reverse=True) if len(bounds) > 1 else bounds


def _loop_corners(loop: ifcopenshell.entity_instance) -> list:
    """The corners of a loop of edges or points; none for an IfcVertexLoop, which bounds no area."""
    if loop.is_a("IfcPolyLoop"):
        return [point.Coordinates for point in loop.Polygon]
    return [edge.EdgeStart.VertexGeometry.Coordinates for edge in getattr(loop, "EdgeList", ())]


def parse_representation(
    units: Units, representation: ifcopenshell.entity_instance, transform: np.ndarray | None = None
):
    """The points of a topology in metres: a vertex's point, an edge's two ends, or the corners of a face's outline,
    each moved by the transformation where one is given."""
    repr_item = representation.Items[0]
    if representation.RepresentationType == "Vertex":
        geometry = repr_item.VertexGeometry.Coordinates

    elif representation.RepresentationType == "Edge":
        geometry = [
            repr_item.EdgeStart.VertexGeometry.Coordinates,
            repr_item.EdgeEnd.VertexGeometry.Coordinates,
        ]

    elif representation.RepresentationType == "Face":
        geometry = face_rings(repr_item)[0]

    else:
        raise Ifc2CAError(f"Unsupported representation type: {representation.RepresentationType!r}")

    if transform is not None:
        points = [geometry] if representation.RepresentationType == "Vertex" else geometry
        points = [tuple(float(v) for v in (transform @ np.array([*point, 1.0]))[:3]) for point in points]
        geometry = points[0] if representation.RepresentationType == "Vertex" else points
    return units.read(geometry, "LENGTHUNIT")


def curve_placement(item: ifcopenshell.entity_instance, start, end) -> np.ndarray:
    """Local axes of a curve member or connection: x along its edge, z the component of its Axis
    normal to x, and y completing a right-handed system."""
    x = np.subtract(end, start, dtype=float)
    x /= np.linalg.norm(x)
    axis = np.array(item.Axis.DirectionRatios, dtype=float)
    z = axis - np.dot(axis, x) * x
    if np.linalg.norm(z) <= 1e-9 * np.linalg.norm(axis):
        raise Ifc2CAError(f"The Axis of {ref_id(item)} is parallel to its edge")
    z /= np.linalg.norm(z)
    placement = np.eye(4)
    placement[:3, 0], placement[:3, 1], placement[:3, 2], placement[:3, 3] = x, np.cross(z, x), z, start
    return placement


def parse_applied_condition(
    units: Units, condition: ifcopenshell.entity_instance, geometry_type: str, should_fix_condition: bool = False
):
    """The stiffness of a condition in each direction of its connection's kind (dx to drz at a point or along a
    line, dx to dz over a surface), in SI units. A missing condition is None on a connection, and rigid on a
    relation (should_fix_condition)."""
    if condition is None:
        if should_fix_condition:
            return FIXED_CONDITIONS[geometry_type]
        else:
            return None

    # An unset stiffness is free (None) on a connection's own condition, and rigid on a relation's
    # (should_fix_condition), as a relation that states no condition is. A stiffness is read in SI by its
    # measure type; True or False as it is.
    unset = True if should_fix_condition else None
    value = lambda v: unset if v is None else units.measure(v.wrappedValue, v.is_a())

    if geometry_type == "Vertex":
        return {
            "dx": value(condition.TranslationalStiffnessX),
            "dy": value(condition.TranslationalStiffnessY),
            "dz": value(condition.TranslationalStiffnessZ),
            "drx": value(condition.RotationalStiffnessX),
            "dry": value(condition.RotationalStiffnessY),
            "drz": value(condition.RotationalStiffnessZ),
        }

    if geometry_type == "Edge":
        return {
            "dx": value(condition.TranslationalStiffnessByLengthX),
            "dy": value(condition.TranslationalStiffnessByLengthY),
            "dz": value(condition.TranslationalStiffnessByLengthZ),
            "drx": value(condition.RotationalStiffnessByLengthX),
            "dry": value(condition.RotationalStiffnessByLengthY),
            "drz": value(condition.RotationalStiffnessByLengthZ),
        }

    if geometry_type == "Face":
        return {
            "dx": value(condition.TranslationalStiffnessByAreaX),
            "dy": value(condition.TranslationalStiffnessByAreaY),
            "dz": value(condition.TranslationalStiffnessByAreaZ),
        }


def _item_data(ifc_file: ifcopenshell.file, units: Units, item: ifcopenshell.entity_instance) -> tuple[dict, object]:
    """An item's attributes in SI units, with its predefined type (ObjectType), its ref_id, the kind of its
    topology (geometry_type) and its points (geometry), and for a face the corners of each opening in it (openings);
    and the item of its topology representation."""
    data = units.attributes(item)

    data["ObjectType"] = ifcopenshell.util.element.get_predefined_type(item)
    data["ref_id"] = ref_id(item)
    representation, transform = resolve_mapped_representation(topology_representation(ifc_file, item))
    repr_item = representation.Items[0]
    data["geometry_type"] = representation.RepresentationType
    data["geometry"] = parse_representation(units, representation, transform)
    if data["geometry_type"] == "Face":
        data["openings"] = units.read(face_rings(repr_item)[1:], "LENGTHUNIT")
    return data, repr_item


def _set_axes(data: dict, placement: np.ndarray, reversed_face: bool):
    """Set an item's origin and orientation from its placement, turned over where its face runs against the
    surface it lies on (reversed_face)."""
    origin, orientation = origin_and_orientation(placement)
    data["origin"] = origin
    data["orientation"] = orientation
    if reversed_face:
        data["orientation"] *= -1


def parse_member(ifc_file: ifcopenshell.file, units: Units, member: ifcopenshell.entity_instance) -> dict:
    """A member's data (_item_data), with its axes, its material and profile (member_data.member_material) and the
    products it is assigned to."""
    data, repr_item = _item_data(ifc_file, units, member)

    if member.is_a("IfcStructuralCurveMember"):
        placement = curve_placement(member, data["geometry"][0], data["geometry"][1])

    elif member.is_a("IfcStructuralSurfaceMember"):
        placement = placement_matrix(units, repr_item.FaceSurface.Position)

    else:
        assert False, member

    _set_axes(data, placement, member.is_a("IfcStructuralSurfaceMember") and not repr_item.SameSense)
    data |= member_material(member)
    data["products"] = [
        rel.RelatingProduct.get_info() for rel in member.HasAssignments or () if rel.is_a("IfcRelAssignsToProduct")
    ]
    return data


def _point_placement(units: Units, connection: ifcopenshell.entity_instance, point) -> np.ndarray:
    """The placement of a point connection: its ConditionCoordinateSystem, or global axes at its point."""
    if connection.ConditionCoordinateSystem is not None:
        return placement_matrix(units, connection.ConditionCoordinateSystem)
    placement = np.eye(4)
    for i, v in enumerate(placement[:3]):
        v[3] = point[i]
    return placement


def parse_connection(ifc_file: ifcopenshell.file, units: Units, connection: ifcopenshell.entity_instance) -> dict:
    """A connection's data (_item_data), with its axes and its applied condition (appliedCondition)."""
    data, repr_item = _item_data(ifc_file, units, connection)

    if connection.is_a("IfcStructuralPointConnection"):
        placement = _point_placement(units, connection, data["geometry"])

    elif connection.is_a("IfcStructuralCurveConnection"):
        placement = curve_placement(connection, data["geometry"][0], data["geometry"][1])

    elif connection.is_a("IfcStructuralSurfaceConnection"):
        placement = placement_matrix(units, repr_item.FaceSurface.Position)

    else:
        assert False, connection

    _set_axes(data, placement, connection.is_a("IfcStructuralSurfaceConnection") and not repr_item.SameSense)
    data["appliedCondition"] = parse_applied_condition(units, connection.AppliedCondition, data["geometry_type"])
    return data


def parse_member_connections(ifc_file: ifcopenshell.file, units: Units, member: dict, connections: list[dict]):
    """The relations that join a parsed member to the given connections (_relation)."""
    by_id = {c["id"]: c for c in connections}
    rels = [rel for rel in ifc_file.by_id(member["id"]).ConnectedBy if rel.RelatedStructuralConnection.id() in by_id]
    return [_relation(ifc_file, units, member, rel, by_id[rel.RelatedStructuralConnection.id()]) for rel in rels]


def _relation(ifc_file: ifcopenshell.file, units: Units, member: dict, rel, connection: dict) -> dict:
    """A relation joining a member to a connection: its ref_id and theirs, its axes (the member's, turned by its
    ConditionCoordinateSystem where it states one), the kind of the connection's topology, its condition, and its
    eccentricity."""
    data = {
        "ref_id": ref_id(rel),
        "related_connection": ref_id(rel.RelatedStructuralConnection),
        "relating_member": ref_id(rel.RelatingStructuralMember),
    }
    if rel.ConditionCoordinateSystem is None:
        data["orientation"] = member["orientation"]
    else:
        _, orientation = origin_and_orientation(placement_matrix(units, rel.ConditionCoordinateSystem))
        # Both hold their axes as rows, and the condition's are given along the member's own.
        data["orientation"] = orientation.dot(member["orientation"])

    conn_repr, _ = resolve_mapped_representation(topology_representation(ifc_file, rel.RelatedStructuralConnection))
    data["geometry_type"] = conn_repr.RepresentationType
    data["appliedCondition"] = parse_applied_condition(
        units, rel.AppliedCondition, data["geometry_type"], should_fix_condition=True
    )
    data["eccentricity"] = _eccentricity(ifc_file, units, rel, member, connection)
    return data


def _eccentricity(ifc_file: ifcopenshell.file, units: Units, rel, member: dict, connection: dict) -> dict | None:
    """The eccentricity of a relation with one. To a point connection, the point on the member (_point_on_member) and
    the connection's point; to another connection, its ConnectionConstraint in SI units. None for a relation without
    one."""
    if not rel.is_a("IfcRelConnectsWithEccentricity"):
        return None
    if not rel.RelatedStructuralConnection.is_a("IfcStructuralPointConnection"):
        return units.info(rel.ConnectionConstraint)
    return {
        "point_on_member": _point_on_member(ifc_file, units, rel, member),
        "point_on_connection": connection["geometry"],
    }


def _point_on_member(ifc_file: ifcopenshell.file, units: Units, rel, member: dict) -> np.ndarray:
    """The point of a member that an eccentric relation joins, which its PointOnRelatingElement gives in the member's
    local axes: along a curve member from its start, kept on the member; on a surface member by the axes of its
    surface, as they are where the face runs against it. As those axes and the corners are rounded apart, one within
    DRAWN of the surface is on it, and one farther off is a gap of the model (connectivity.relation_gaps)."""
    local = units.attribute(rel.ConnectionConstraint.PointOnRelatingElement, "Coordinates")
    if member["geometry_type"] == "Face":
        face = topology_representation(ifc_file, rel.RelatingStructuralMember).Items[0]
        x, y, z = (*local, 0.0)[:3]
        point = (placement_matrix(units, face.FaceSurface.Position) @ np.array([x, y, z, 1.0]))[:3]
        return drawn_on_polygon(point, rings(member), DRAWN)
    start, end = (np.array(point) for point in member["geometry"])
    length = float(np.linalg.norm(start - end))
    return start + (end - start) * min(max(0.0, local[0]), length) / length


def _negative_stiffnesses(condition: ifcopenshell.entity_instance | None) -> list[str]:
    """The attributes of a boundary condition that state a negative stiffness, each with its value in the file."""
    values = {} if condition is None else condition.get_info()
    numbers = {name: getattr(value, "wrappedValue", None) for name, value in values.items()}
    return [f"{name} {number:g}" for name, number in numbers.items() if isinstance(number, float) and number < 0.0]


def warn_negative_stiffnesses(ifc_file: ifcopenshell.file, members: list[dict], connections: list[dict]):
    """Log a warning naming the point and curve connections, and the members' relationships to them, that state a
    negative stiffness. IFC4 allows one, and no longer gives -1 the meaning of a rigid direction that IFC2X3 gave it,
    which a file may still be written by. The springs of surface connections are not written, which has a warning of its
    own."""
    sprung = [conn for conn in connections if conn["geometry_type"] != "Face"]
    names = {conn["ref_id"]: message_name(conn["ref_id"], conn.get("Name")) for conn in sprung}
    stated = list(names.items())
    for member in members:
        where = message_name(member["ref_id"], member.get("Name"))
        for rel in member["connections"]:
            if rel["related_connection"] in names:
                stated.append((rel["ref_id"], f"{where} to {names[rel['related_connection']]}"))
    lines = []
    for reference, where in stated:
        negative = _negative_stiffnesses(ifc_file.by_id(int(reference.split("|")[1])).AppliedCondition)
        if negative:
            lines.append(f"{where}: {', '.join(negative)}")
    if lines:
        logger.warning(
            "\n".join(
                [
                    f"{len(lines)} condition(s) state a negative stiffness, which is applied as it stands: a spring that "
                    "pushes on the way the joint moves. IFC2X3 wrote -1 for a rigid direction, which IFC4 states as true. "
                    "State true where a direction is meant to be rigid:",
                    *lines,
                ]
            )
        )


def check_shared_placement(units: Units, model: ifcopenshell.entity_instance, items: list, shared: np.ndarray):
    """IFC4 asks every structural item of an analysis model to use the model's SharedPlacement, so that the
    items' topology shares one frame, and ifc2ca reads the topology in that frame. Items placed otherwise
    raise Ifc2CAError, naming them and where they are placed. Without a SharedPlacement the frame is the
    identity, which every item's placement is then compared with. Placements are compared, and shown, in the
    file's length unit."""
    placements = [get_placement(item.ObjectPlacement) for item in items]
    scale = max([1.0, *[float(np.abs(p[:3, 3]).max()) for p in [shared, *placements]]])
    lines = []
    for item, placement in zip(items, placements):
        if np.allclose(placement[:3, :3], shared[:3, :3], rtol=0.0, atol=1e-9) and np.allclose(
            placement[:3, 3], shared[:3, 3], rtol=0.0, atol=1e-9 * scale
        ):
            continue
        at = ", ".join(f"{float(v):.6g}" for v in placement[:3, 3])
        lines.append(f"{message_name(ref_id(item), item.Name)}, placed at ({at}) {units.symbol('LENGTHUNIT')}")
    if lines:
        where = "its SharedPlacement" if model.SharedPlacement else "the identity, as it has no SharedPlacement"
        raise Ifc2CAError(
            "\n".join(
                [
                    f"{len(lines)} structural item(s) are not placed where the analysis model places its items, "
                    f"{where}. IFC asks every item of a model to use the model's SharedPlacement, so that their "
                    "topology shares one frame. Give these the model's placement, with their topology written "
                    "in it:",
                    *lines,
                ]
            )
        )
