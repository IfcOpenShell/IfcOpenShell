# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2020, 2021 Dion Moult <dion@thinkmoult.com>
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

import math
import traceback
from collections.abc import Callable, Iterable
from math import sin
from typing import Literal, TypedDict, Union

import bmesh
import bpy
import ifcopenshell
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.structural
import ifcopenshell.util.unit
import ifcopenshell.util.unit as ifcunit
import numpy as np
import numpy.typing as npt
from mathutils import Vector

import bonsai.tool as tool
from bonsai.bim.module.structural.shader import ARROW_HEAD_FLARE, DecorationShader


class MemberInfo(TypedDict):
    member: ifcopenshell.entity_instance
    activities: list[tuple[ifcopenshell.entity_instance, float]]


LoadConfigItem = TypedDict(
    "LoadConfigItem", {"pos": float, "descr": Literal["start", "end", "middle"], "load values": np.ndarray}
)


class DiscreteConfigItem(TypedDict):
    pos: float
    values: list[float]


ParsedLoad = TypedDict(
    "ParsedLoad",
    {
        "constant force": list[float],
        "quadratic force": list[float],
        "sinus force": list[float],
        "linear load configuration": list[list[LoadConfigItem]],
        "point load configuration": list[list[DiscreteConfigItem]],
    },
)


class LoadByDirection(TypedDict):
    constant: float
    quadratic: float
    sinus: float
    polyline: list[list[float]]


ProcessedLoad = TypedDict(
    "ProcessedLoad",
    {
        "linear loads": dict[str, LoadByDirection] | None,
        "max linear load": float,
        "discrete loads": list[list[DiscreteConfigItem]],
    },
)


PLANAR_LOAD_COLOR = (0.2, 0.0, 1.0, 1.0)


def box_crosses_segments(
    left: float, low: float, width: float, height: float, segments: Iterable[tuple[Iterable, Iterable]]
) -> bool:
    """Whether a label's box, from (left, low) and of a width and height in 2D, touches any of the lines given as
    pairs of end points, so that labels can keep off arrows and arcs as well as each other"""
    right, high = left + width, low + height
    for (x1, y1), (x2, y2) in segments:
        if max(x1, x2) < left or min(x1, x2) > right or max(y1, y2) < low or min(y1, y2) > high:
            continue  # Nowhere near, which most lines are; quick to rule out, as this runs on every redraw.
        # Clip the line to the box (Liang-Barsky): any part left means it crosses the box.
        t0, t1 = 0.0, 1.0
        dx, dy = x2 - x1, y2 - y1
        for p, q in ((-dx, x1 - left), (dx, right - x1), (-dy, y1 - low), (dy, high - y1)):
            if p == 0:
                if q < 0:
                    break  # Parallel to this edge and outside it.
                continue
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                break
        else:
            return True
    return False


class ScreenGrid:
    """Label boxes and lines on screen, kept by the cells of a grid they touch, so that a label being placed is
    tested only against those near it, as this runs on every redraw with as many labels as loads shown"""

    def __init__(self, cell: float = 64.0) -> None:
        self.cell = cell
        self.boxes: dict[tuple[int, int], list[tuple[float, float, float, float]]] = {}
        self.segments: dict[tuple[int, int], list[tuple[Iterable, Iterable]]] = {}

    def get_cells(self, left: float, low: float, right: float, high: float) -> Iterable[tuple[int, int]]:
        c = self.cell
        for i in range(math.floor(left / c), math.floor(right / c) + 1):
            for j in range(math.floor(low / c), math.floor(high / c) + 1):
                yield i, j

    def add_box(self, left: float, low: float, width: float, height: float) -> None:
        for cell in self.get_cells(left, low, left + width, low + height):
            self.boxes.setdefault(cell, []).append((left, low, width, height))

    def add_segment(self, start: Iterable, end: Iterable) -> None:
        (x1, y1), (x2, y2) = start, end
        for cell in self.get_cells(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)):
            self.segments.setdefault(cell, []).append((start, end))

    def overlaps_box(self, left: float, low: float, width: float, height: float, margin: float = 0.0) -> bool:
        """Whether a box comes within margin of a box added"""
        for cell in self.get_cells(left - margin, low - margin, left + width + margin, low + height + margin):
            for bl, bb, bw, bh in self.boxes.get(cell, ()):
                if left < bl + bw + margin and bl < left + width + margin and low < bb + bh + margin:
                    if bb < low + height + margin:
                        return True
        return False

    def crosses_segment(self, left: float, low: float, width: float, height: float) -> bool:
        """Whether a box touches any line added"""
        return any(
            box_crosses_segments(left, low, width, height, self.segments.get(cell, ()))
            for cell in self.get_cells(left, low, left + width, low + height)
        )


class ShaderInfo:
    # Values of a load being edited, by load id, shown in place of its own until the edit is confirmed or cancelled.
    preview: dict[int, dict[str, Union[float, None]]] = {}

    # Other add-ons drawing the forces at a point their own way, such as added by the parallelogram law. Each is
    # called as drawer(builder, forces, activities, location, axes, scale, size), after forces of no size are left
    # out, for point loads and for the resultants of line loads alike:
    #   forces: the X, Y and Z components of each force in Blender's axes, as numpy arrays;
    #   activities: the id of the applied load each force is, or 0, to pass to add_force_arrow so it can be picked;
    #   location: the point; axes: a matrix whose columns are the X, Y and Z axes shown, global or the item's own;
    #   scale: Blender length per unit of force; size: the longest arrow's length, which heads and dashes suit.
    # One that returns True has drawn them, and Bonsai draws nothing more there. One that raises is reported, what
    # it drew is taken away, and the next drawer, or Bonsai, draws them instead. Of the builder, a drawer may use
    # add_force_arrow, add_dashed_line, get_label_side, force_unit, and text_info, a list of labels each a dict of
    # "position", "text", "color" and "away", the direction the label keeps to from its position.
    point_force_drawers: list[Callable[..., bool]] = []

    def __init__(self) -> None:
        self.is_empty = True
        self.shader = DecorationShader()
        self.curve_members: dict[str, MemberInfo] = {}
        self.point_members: dict[str, MemberInfo] = {}
        self.surface_members: dict[str, MemberInfo] = {}
        self.text_info = []
        self.info = []
        self.pickables = []
        self.tagging_object = None
        self.force_unit = ""
        self.moment_unit = ""
        self.linear_force_unit = ""
        self.linear_moment_unit = ""
        self.planar_force_unit = ""

    def update(self) -> None:
        self.info = []
        self.text_info = []
        # Arrows that stand for one applied load, so that they can be picked in the viewport to edit it.
        self.pickables = []
        self.tagging_object = None
        self.curve_members = {}
        self.point_members = {}
        self.surface_members = {}
        self.get_force_units()
        self.get_structural_elements_and_activities()
        self.get_linear_loads()
        self.get_point_loads()
        self.get_planar_loads()
        self.get_temperature_loads()
        self.tag_new_entries(None)
        self.get_imperfections()
        if len(self.info) or len(self.text_info):
            self.is_empty = False

    def get_force_units(self) -> None:
        # Only units assigned to the project apply. A derived unit the project does not declare is composed
        # from its force and length units (N/mm in a mm project). IFC does not say what an undeclared unit is,
        # and ifcopenshell.util.unit.calculate_unit_scale takes it as SI (N/m), so declaring it is safer.
        ifc_file = tool.Ifc.get()
        project_units = {
            t: ifcunit.get_project_unit(ifc_file, t)
            for t in (
                "FORCEUNIT",
                "LENGTHUNIT",
                "TORQUEUNIT",
                "LINEARFORCEUNIT",
                "LINEARMOMENTUNIT",
                "PLANARFORCEUNIT",
                "THERMODYNAMICTEMPERATUREUNIT",
            )
        }
        linear_force_units = [u for u in [project_units["LINEARFORCEUNIT"]] if u]
        linear_moment_units = [u for u in [project_units["LINEARMOMENTUNIT"]] if u]
        planar_force_units = [u for u in [project_units["PLANARFORCEUNIT"]] if u]

        force_unit = project_units["FORCEUNIT"]
        self.force_unit = ifcunit.get_unit_symbol(force_unit) if force_unit else "N"

        length_unit = project_units["LENGTHUNIT"]
        length_unit = ifcunit.get_unit_symbol(length_unit) if length_unit else "m"
        torque_unit = project_units["TORQUEUNIT"]
        self.moment_unit = ifcunit.get_unit_symbol(torque_unit) if torque_unit else self.force_unit + "." + length_unit

        # Derived units missing from the file are composed from the force and length units.
        first = self.force_unit
        second = length_unit
        for e in linear_force_units[0].Elements if linear_force_units else ():
            if e.Unit.UnitType == "FORCEUNIT":
                first = ifcunit.get_unit_symbol(e.Unit)
            if e.Unit.UnitType == "LENGTHUNIT":
                second = ifcunit.get_unit_symbol(e.Unit)
        self.linear_force_unit = first + "/" + second

        first = self.force_unit
        second = length_unit
        for e in linear_moment_units[0].Elements if linear_moment_units else ():
            if e.Unit.UnitType == "FORCEUNIT":
                first = ifcunit.get_unit_symbol(e.Unit)
            if e.Unit.UnitType == "LENGTHUNIT":
                second = ifcunit.get_unit_symbol(e.Unit)
        self.linear_moment_unit = first + "." + second + "/" + second

        first = self.force_unit
        second = length_unit + "2"
        for e in planar_force_units[0].Elements if planar_force_units else ():
            if e.Unit.UnitType == "FORCEUNIT":
                first = ifcunit.get_unit_symbol(e.Unit)
            if e.Unit.UnitType == "LENGTHUNIT":
                second = ifcunit.get_unit_symbol(e.Unit) + "2"
            if e.Unit.UnitType == "AREAUNIT":
                second = ifcunit.get_unit_symbol(e.Unit)
        self.planar_force_unit = first + "/" + second
        temp_unit = project_units["THERMODYNAMICTEMPERATUREUNIT"]
        self.temperature_unit = ifcunit.get_unit_symbol(temp_unit) if temp_unit else "K"

    def get_structural_elements_and_activities(self) -> None:
        """fills self.point_members, self.curve_members and self.surface_members dictionaries"""

        def populate_members_dict(
            dict_name: Literal["point_members", "curve_members", "surface_members"],
            element: ifcopenshell.entity_instance,
            activity: ifcopenshell.entity_instance,
            factor: float,
        ) -> None:
            """
            fills self.point_members, self.curve_members and self.surface_members dictionaries
            thoses dicts will contain the structural member global id as key and a second dict as value
            the second dict contais two keys, as follow:
            {
                "member": the strucutral member itself
                "activities: list[(activity, factor)] for each activity applied to the member
            }
            dict_name: "point_members", "curve_members" or "surface_members"
            element: IfcStructuralMember
            activity: IfcStructuralActivity
            factor: float to multiply the loads values in the structural activity
            """
            dic = getattr(self, dict_name, None)
            if dic is None:
                return
            member = dic.get(element.GlobalId)
            if member is None:
                dic.update({element.GlobalId: {"member": element, "activities": [(activity, factor)]}})
            else:
                member["activities"].append((activity, factor))

        def recursive_subgroups(
            groups: list[ifcopenshell.entity_instance],
            rec_limit: int,
            activity_type: Literal["Action", "External Reaction"],
            factor: float = 1,
        ) -> None:
            """
            Recursively fills self.point_members, self.curve_members and self.surface_members dictionaries
            with the structural members to wich the activities in the load group and its subgroups are applied
            it also creates a list with all the activities applied to that member that are in the same
            load group or subgroup (see populate_members_dict description)

            groups: list of Ifc load case, load group or load combination
            rec_limit: maximum number of recursions
            activity_type: "Action" or "External Reaction"
            factor: the factor applied to the group, default = 1
                    this factor will be multiplied by the group coefficient and the factor of a
                    IfcRelAssignsToGroupByFactor relationship of subgroups in load combinations

            """
            if rec_limit == 0 or len(groups) == 0:
                return None
            for group in groups:
                subgorups = []
                activities = []
                relationship = [rel for rel in group.IsGroupedBy]
                coef = getattr(group, "Coefficient", 1.0)
                group_coef = coef if coef is not None else 1.0

                for rel in relationship:
                    if rel.is_a("IfcRelAssignsToGroupByFactor") and rel.Factor is not None:
                        rel_factor = rel.Factor
                    else:
                        rel_factor = 1.0
                    objects = rel.RelatedObjects
                    subgorups = [sg for sg in objects if sg.is_a("IfcStructuralLoadGroup")]
                    activities = [a for a in objects if a.is_a("IfcStructuralActivity")]
                    total_factor = factor * group_coef * rel_factor
                    for activity in activities:
                        if len(activity.AssignedToStructuralItem):
                            element = activity.AssignedToStructuralItem[0].RelatingElement
                            if element is not None:
                                if activity_type == "Action":
                                    if element.is_a("IfcStructuralCurveMember"):
                                        populate_members_dict("curve_members", element, activity, total_factor)
                                    elif element.is_a("IfcStructuralPointConnection"):
                                        populate_members_dict("point_members", element, activity, total_factor)
                                    elif element.is_a("IfcStructuralSurfaceMember"):
                                        populate_members_dict("surface_members", element, activity, total_factor)

                                elif (
                                    activity_type == "External Reaction"
                                    and getattr(element, "AppliedCondition", None) is not None
                                ):
                                    if element.is_a("IfcStructuralCurveMember"):
                                        populate_members_dict("curve_members", element, activity, total_factor)
                                    elif element.is_a("IfcStructuralPointConnection"):
                                        populate_members_dict("point_members", element, activity, total_factor)
                                    elif element.is_a("IfcStructuralSurfaceMember"):
                                        populate_members_dict("surface_members", element, activity, total_factor)
                    recursive_subgroups(subgorups, rec_limit - 1, activity_type, factor=total_factor)

        props = tool.Structural.get_structural_props()
        file = tool.Ifc.get()
        try:
            group = file.by_id(int(props.load_group_to_show))
        except (ValueError, RuntimeError):
            return  # No load group is chosen, or the chosen one was removed.
        if group.is_a("IfcStructuralLoadGroup"):
            recursive_subgroups([group], 10, props.activity_type)

    def tag_new_entries(self, obj: Union[bpy.types.Object, None]) -> None:
        """Mark the drawing data added so far without an item as belonging to the item just drawn.

        Each load type draws one structural item at a time, calling this with the next item before
        drawing it, so that a load's arrows and values hide with their item.
        """
        if self.tagging_object is not None:
            for entry in self.info + self.text_info:
                entry.setdefault("object", self.tagging_object)
        self.tagging_object = obj.name if obj else None

    def get_planar_loads(self) -> None:
        """get the necessary information to render the planar load representation in 3D and its text information"""

        shader = self.shader.new("PLANAR LOAD")
        props = tool.Structural.get_structural_props()
        reference_frame = props.reference_frame
        loaded = []
        for value in self.surface_members.values():
            surf = value["member"]
            activity_list = value["activities"]
            if len(activity_list) == 0:
                continue
            rotation = self.get_surface_member_rotation(surf)
            # Loads all per projected area are drawn as given, and labelled so; others are added per true area.
            projected = all(ifcopenshell.util.structural.is_projected(a) for a, _ in activity_list)
            values = self.get_planar_loads_values(activity_list, rotation, per_true_area=not projected)
            # A leftover such as RFEM's 1.9e-308 has no length (its square underflows): it is not a load to draw.
            if np.linalg.norm(values):
                loaded.append((surf, activity_list, rotation, projected, values))
        # One scale for every surface, so that their loads compare.
        maximum = max((float(np.max(np.abs(values))) for *_, values in loaded), default=0.0)
        for surf, activity_list, rotation, projected, values in loaded:
            self.tag_new_entries(tool.Ifc.get_object(surf))
            orientation = np.eye(3)
            if reference_frame == "LOCAL_COORDS":
                orientation = rotation
            blender_object: bpy.types.Object = tool.Ifc.get_object_by_identifier(getattr(surf, "GlobalId", None))
            mat = blender_object.matrix_world
            mesh: bpy.types.Mesh = blender_object.data

            positions = []
            indices = []
            coord = []
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.triangulate(bm, faces=bm.faces)
            bm.edges.ensure_lookup_table()
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()

            outline, edges = [], []
            for v in bm.verts:
                p1 = np.array(mat @ v.co)
                positions.append(p1)
                p2 = p1 - (orientation @ values) * 0.2 / maximum
                positions.append(p2)
                coord.append((float(p1[0] + p1[1]), 0, 1))
                coord.append((float(p1[0] + p1[1]), 1, 1))
            for e in bm.edges:
                if len(e.link_faces) > 1:
                    continue
                indices.append((2 * e.verts[0].index, 2 * e.verts[0].index + 1, 2 * e.verts[1].index))
                indices.append((2 * e.verts[0].index + 1, 2 * e.verts[1].index, 2 * e.verts[1].index + 1))
                outline.append((positions[2 * e.verts[0].index + 1], positions[2 * e.verts[1].index + 1]))
                edges.append((positions[2 * e.verts[0].index], positions[2 * e.verts[1].index]))
            for p in bm.faces:
                indices.append((2 * p.verts[0].index + 1, 2 * p.verts[1].index + 1, 2 * p.verts[2].index + 1))
            bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts, edges=bm.edges)
            bm.faces.ensure_lookup_table()
            center = bm.faces[0].calc_center_bounds()

            self.text_info.append(
                {
                    "position": mat @ center - Vector((orientation @ values) * 0.2 / maximum),
                    "text": self.get_planar_load_label(values, props.force_decimals, projected),
                    "color": PLANAR_LOAD_COLOR,
                }
            )

            self.info.append(
                {
                    "shader": shader,
                    "args": {"position": positions, "coord": coord},
                    "indices": indices,
                    "uniforms": [["color", PLANAR_LOAD_COLOR], ["spacing", 0.2]],
                }
            )
            # The drawing is of the loads' sum, so it can be clicked to edit a load only when it is of one.
            if len(activity_list) == 1:
                self.add_load_pickable(activity_list[0][0], outline, edges)

    def get_planar_load_label(self, values: np.ndarray, decimals: int, projected: bool = False) -> str:
        """An area load's components in the reference frame shown, each named by its axis.

        Only the components that show at the decimals chosen are given, or the largest to two significant figures if
        none does. A load normal to a wall is horizontal, so a label of Z alone read 0 in global axes."""
        parts = [f"{axis} {v:.{decimals}f}" for axis, v in zip("XYZ", values) if round(float(v), decimals) != 0]
        if not parts:
            i = int(np.argmax(np.abs(values)))
            parts = [f"{'XYZ'[i]} {values[i]:.2g}"]
        return f"{', '.join(parts)} {self.planar_force_unit}{' projected' if projected else ''}"

    def get_planar_loads_values(
        self,
        activity_list: list[tuple[ifcopenshell.entity_instance, float]],
        element_rotation_matrix: np.ndarray,
        per_true_area: bool = True,
    ) -> np.ndarray:
        """
        returns a numpy array with the sum of the values of structural activities
        applied loads in each direction, multiplied by the factors in load combinations
        per_true_area: whether forces given per projected area are turned into forces per true area of the member,
                       as they must be to be added to others; otherwise they are as given
        """
        values = np.zeros(3)
        for item in activity_list:
            activity = item[0]
            factor = item[1]
            load = activity.AppliedLoad
            # A configuration of one value at no location, as RFEM 6 writes, is that value over the whole surface.
            if load is not None and load.is_a("IfcStructuralLoadConfiguration"):
                if not load.Locations and len(load.Values) == 1:
                    load = load.Values[0]
            temp = np.zeros(3)
            if load is not None and load.is_a("IfcStructuralLoadPlanarForce"):
                temp[0] = load.PlanarForceX if load.PlanarForceX is not None else 0
                temp[1] = load.PlanarForceY if load.PlanarForceY is not None else 0
                temp[2] = load.PlanarForceZ if load.PlanarForceZ is not None else 0
            temp = temp * factor
            if per_true_area:
                temp *= ifcopenshell.util.structural.get_true_length_factor(
                    activity, temp, element_rotation_matrix[:, 2]
                )
            transform = self.get_activity_transform_matrix(activity, element_rotation_matrix)
            values += transform @ temp
        return values

    def get_object_rotation(self, element: ifcopenshell.entity_instance) -> np.ndarray:
        """The rotation of a structural item's object in Blender's axes.

        An item's topology, Axis, face plane and ConditionCoordinateSystem are in its own coordinates, which its
        placement turns: its local axes turn with it."""
        obj = tool.Ifc.get_object(element)
        if not isinstance(obj, bpy.types.Object):
            return np.eye(3)
        return np.array(obj.matrix_world.to_quaternion().to_matrix())

    def get_surface_member_rotation(self, surface_member: ifcopenshell.entity_instance) -> np.ndarray:
        """returns the rotation matrix of a structural surface member"""
        representation = ifcopenshell.util.representation.get_representation(surface_member, "Model")
        repr_item = representation.Items[0]
        placement = ifcopenshell.util.placement.get_placement(repr_item.FaceSurface.Position)
        return self.get_object_rotation(surface_member) @ placement[0:3, 0:3]

    def get_point_connection_rotation(self, point_connection: ifcopenshell.entity_instance) -> np.ndarray:
        """returns the rotation matrix of a structural point connection"""
        # IFC2X3 has no ConditionCoordinateSystem.
        if getattr(point_connection, "ConditionCoordinateSystem", None) is not None:
            placement = ifcopenshell.util.placement.get_placement(point_connection.ConditionCoordinateSystem)
        else:
            placement = np.eye(4)
        return self.get_object_rotation(point_connection) @ placement[0:3, 0:3]

    def get_curve_member_rotation(self, curve_member: ifcopenshell.entity_instance) -> np.ndarray | None:
        """returns the rotation matrix of a structural curve member"""
        edge = None
        if getattr(curve_member, "Representation", None):
            for rep in curve_member.Representation.Representations or ():
                for item in getattr(rep, "Items", None) or ():
                    if (
                        item.is_a("IfcEdge")
                        and getattr(item, "EdgeStart", None)
                        and getattr(item.EdgeStart, "VertexGeometry", None)
                        and getattr(item, "EdgeEnd", None)
                        and getattr(item.EdgeEnd, "VertexGeometry", None)
                    ):
                        edge = item
                        break
                if edge:
                    break
        if edge:
            origin = edge.EdgeStart.VertexGeometry.Coordinates
            end = edge.EdgeEnd.VertexGeometry.Coordinates
            x = [c2 - c1 for c1, c2 in zip(origin, end)]
            x_norm = float(np.linalg.norm(x))
            if x_norm > 1e-9:
                x_unit = np.asarray(x, dtype=float) / x_norm
                axis_dir = getattr(curve_member, "Axis", None)
                z = axis_dir.DirectionRatios if axis_dir else None
                if z is not None:
                    z_norm = float(np.linalg.norm(z))
                    if (
                        z_norm <= 1e-9
                        or float(np.linalg.norm(np.cross(np.asarray(z, dtype=float) / z_norm, x_unit))) < 1e-6
                    ):
                        z = None
                if z is None:
                    for candidate in ((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)):
                        if float(np.linalg.norm(np.cross(candidate, x_unit))) >= 1e-6:
                            z = candidate
                            break
                # Local x runs along the edge and local z lies in the plane of Axis and the edge.
                # a2p would keep Axis and tilt x instead, off a sloped member.
                y_unit = np.cross(np.asarray(z, dtype=float), x_unit)
                y_unit /= np.linalg.norm(y_unit)
                z_unit = np.cross(x_unit, y_unit)
                return self.get_object_rotation(curve_member) @ np.column_stack((x_unit, y_unit, z_unit))
        member_name = (
            getattr(curve_member, "Name", None) or getattr(curve_member, "GlobalId", None) or f"#{curve_member.id()}"
        )
        print(
            f"WARNING: Structural curve member '{member_name}' (#{curve_member.id()}) has no valid IfcEdge topology; "
            "skipping load drawing."
        )
        return None

    def get_activity_transform_matrix(
        self, activity: ifcopenshell.entity_instance, element_rotation_matrix: np.ndarray
    ) -> np.ndarray:
        """The matrix turning an activity's load values into the reference frame shown, in Blender's axes.

        Global values are given in the axes of the activity's analysis model, which need not be the project's: RFEM
        points Z down. They are turned into the project's axes first, for point, line and area loads alike."""
        global_or_local = activity.GlobalOrLocal
        props = tool.Structural.get_structural_props()
        reference_frame = props.reference_frame
        transform_matrix = np.eye(3)
        if reference_frame == "LOCAL_COORDS" and global_or_local != reference_frame:
            transform_matrix = np.linalg.inv(element_rotation_matrix)
        elif reference_frame == "GLOBAL_COORDS" and global_or_local != reference_frame:
            transform_matrix = element_rotation_matrix
        if global_or_local != "LOCAL_COORDS":
            transform_matrix = transform_matrix @ ifcopenshell.util.structural.get_global_axes(activity)
        return transform_matrix

    def get_point_loads(self) -> None:
        """get the necessary information to render the point load representation in 3D and its text information"""

        list_of_point_connections = self.point_members
        for value in list_of_point_connections.values():
            conn = value["member"]
            self.tag_new_entries(tool.Ifc.get_object(conn))
            activity_list = value["activities"]
            if len(activity_list) == 0:
                continue
            blender_object = tool.Ifc.get_object_by_identifier(getattr(conn, "GlobalId", None))
            if blender_object.type == "MESH":
                conn_location = blender_object.matrix_world @ blender_object.data.vertices[0].co
                rotation = self.get_point_connection_rotation(conn)
                self.get_point_force_args(activity_list, conn_location, rotation)
                # Moments keep their own symbol; forces are drawn above.
                loads = self.get_point_loads_values(activity_list, rotation)
                self.get_point_moment_args(loads[3:], conn_location, rotation)

    def get_point_force_args(
        self, activity_list: list[tuple[ifcopenshell.entity_instance, float]], location: Vector, rotation: np.ndarray
    ) -> None:
        """Draw the point forces applied at a point"""
        # In the order they were applied, which is how a tip-to-tail chain is usually drawn.
        items = sorted(activity_list, key=lambda item: item[0].id())
        forces = [self.get_point_loads_values([item], rotation)[:3] for item in items]
        self.draw_point_forces(forces, location, rotation, [item[0].id() for item in items])

    def draw_point_forces(
        self,
        forces: list[np.ndarray],
        location: Vector,
        rotation: np.ndarray,
        activities: Union[list[int], None] = None,
    ) -> None:
        """Draw point forces at a point from the point outwards, to scale, as chosen by force_display: the
        components or the resultant of their sum, or both, unless one of point_force_drawers draws them.

        forces: the X, Y and Z components of each force, in the reference frame being shown
        activities: the id of the activity applying each force, if any
        """
        props = tool.Structural.get_structural_props()
        location = np.array(location)
        if props.reference_frame == "LOCAL_COORDS":
            forces = [rotation @ force for force in forces]
        kept = [
            (force, activity)
            for force, activity in zip(forces, activities or [0] * len(forces))
            if np.linalg.norm(force)
        ]
        if not kept:
            return
        forces = [force for force, _ in kept]
        activities = [activity for _, activity in kept]
        # Arrows can be picked to edit their load only when they stand for one applied load.
        single = activities[0] if len(activities) == 1 else 0
        resultant = sum(forces)

        # All forces share one scale so that their lengths compare, as in a graphical solution.
        longest = max(np.linalg.norm(resultant), *(np.linalg.norm(force) for force in forces))
        if props.force_scale:
            scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get()) / props.force_scale
        else:
            scale = 2 / longest
        # Arrowheads, shafts and dashes are sized to the longest arrow, so they read the same at any scale.
        size = longest * scale

        axes = rotation if props.reference_frame == "LOCAL_COORDS" else np.eye(3)
        for drawer in self.point_force_drawers:
            drawn = len(self.info), len(self.text_info), len(self.pickables)
            try:
                if drawer(self, forces, activities, location, axes, scale, size):
                    return
            except Exception:
                # An add-on's error is its own: what it drew is taken away, and the loads are drawn without it.
                traceback.print_exc()
                del self.info[drawn[0] :], self.text_info[drawn[1] :], self.pickables[drawn[2] :]

        values = axes.T @ resultant
        axis_colors = [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)]
        components = [(values[j] * axes[:, j], axis_colors[j]) for j in range(3) if abs(values[j]) > 1e-9]
        # A choice since removed, saved in a .blend, reads as none: drawn as the default.
        mode = props.force_display or "BOTH"
        if mode == "RESULTANT":
            vectors, show_resultant = [], True
        else:
            vectors = components
            # A resultant drawn over a single component would only hide it.
            show_resultant = mode == "BOTH" and len(components) > 1

        for vector, color in vectors:
            label = f"{np.linalg.norm(vector):.{props.force_decimals}f} {self.force_unit}"
            self.add_force_arrow(location, location + vector * scale, color, label, size, activity=single)

        if show_resultant:
            label = f"{'R = ' if len(forces) > 1 else ''}{np.linalg.norm(resultant):.{props.force_decimals}f} {self.force_unit}"
            if abs(resultant[1]) < 1e-9:
                label += f" at {np.degrees(np.arctan2(resultant[2], resultant[0])):.{props.angle_decimals}f} deg"
            # Alpha 2 because the shader caps opacity at half of it; the resultant draws fully opaque.
            # Labelled to the side, above, as a resultant often runs along one of the forces.
            self.add_force_arrow(
                location,
                location + resultant * scale,
                (1, 1, 1, 2),
                label,
                size,
                spacing=0.3,
                label_away=self.get_label_side(resultant, np.array((0, 0, 1.0))),
                activity=single,
            )

    def get_label_side(self, vector: np.ndarray, towards: np.ndarray) -> np.ndarray:
        """Get the direction square to a vector, in the X-Z plane where possible, on the side of towards"""
        direction = vector / np.linalg.norm(vector)
        side = np.array((-direction[2], 0, direction[0]))
        if not np.linalg.norm(side):
            side = self.get_perpendicular_axes(direction)[0]
        if np.dot(side, towards) < 0 or (abs(np.dot(side, towards)) < 1e-9 and side[2] < 0):
            side = -side
        return side / np.linalg.norm(side)

    def get_perpendicular_axes(self, direction: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        helper = np.array((0, 0, 1)) if abs(direction[2]) < 0.9 else np.array((1, 0, 0))
        d2 = np.cross(direction, helper)
        d2 = d2 / np.linalg.norm(d2)
        return d2, np.cross(direction, d2)

    def add_force_arrow(
        self,
        tail: np.ndarray,
        tip: np.ndarray,
        color: tuple,
        label: str,
        size: float,
        spacing: float = 0.2,
        label_away: Union[np.ndarray, None] = None,
        label_at_middle: bool = False,
        activity: int = 0,
    ) -> None:
        """Add an arrow from tail to tip, its head and shaft sized to size, the longest arrow drawn with it.

        spacing: the shaft's width, 0.2 for a force and 0.3 for a resultant, scaled by Arrow Thickness
        label_away: the direction its label keeps to, along the arrow if None
        label_at_middle: label it at its middle rather than its tip, as a tip-to-tail chain's arrows are
        activity: the id of the applied load it is, if one, so that picking it edits that load
        """
        length = np.linalg.norm(tip - tail)
        if not length:
            return
        direction = (tip - tail) / length
        # The shader works in units of a fifth of size: the head is 2 * spacing of them long.
        unit = size / 5
        # The shader draws within a triangle from the tip, which is made wide enough at the head's base for its
        # flare, ARROW_HEAD_FLARE of its length to either side: a long arrow's would otherwise narrow its head.
        spread = max(1.0, 1.1 * ARROW_HEAD_FLARE * length / unit)
        d2, d3 = self.get_perpendicular_axes(direction)
        d2, d3 = d2 * unit * spread, d3 * unit * spread
        self.info.append(
            {
                "shader": self.shader.new("SINGLE FORCE"),
                "args": {
                    "position": [tip, tail + d2, tail - d2, tail + d3, tail - d3],
                    "coord": [
                        (0, 0, 0),
                        (spread, length / unit, 0),
                        (-spread, length / unit, 0),
                        (spread, length / unit, 0),
                        (-spread, length / unit, 0),
                    ],
                },
                "indices": [(0, 1, 2), (0, 3, 4)],
                # The shader sizes the shaft and the head from spacing, so the thickness scales them together.
                "uniforms": [
                    ["color", color],
                    ["spacing", float(spacing * tool.Structural.get_structural_props().arrow_thickness)],
                ],
                # On screen, labels keep off it.
                "segment": (tail, tip),
            }
        )
        if activity:
            pickable = {"tail": tail, "tip": tip, "activity": activity, "info": len(self.info) - 1}
            self.pickables.append(pickable)
        # Labelled beside the tip, as arrows often share their tail.
        away = direction if label_away is None else label_away
        position = (tail + tip) / 2 if label_at_middle else tip
        self.text_info.append({"position": position, "text": label, "color": color, "away": away})

    def add_dashed_line(
        self, start: np.ndarray, end: np.ndarray, size: float, color: tuple, dashed: bool = True
    ) -> None:
        """Add a line from start to end, dashed unless not, its width and dashes suited to size"""
        width = size * 0.003
        length = np.linalg.norm(end - start)
        if not length:
            return
        d2, d3 = self.get_perpendicular_axes((end - start) / length)
        position, indices = [], []
        for axis in (d2, d3):
            n = len(position)
            position += [start + width * axis, start - width * axis, end + width * axis, end - width * axis]
            indices += [(n, n + 1, n + 2), (n + 1, n + 3, n + 2)]
        self.info.append(
            {
                "shader": self.shader.new("DASHED LINE"),
                "args": {"position": position, "coord": [(1, 0, 0), (-1, 0, 0), (1, length, 0), (-1, length, 0)] * 2},
                "indices": indices,
                # A spacing far longer than the line draws it solid.
                "uniforms": [["color", color], ["spacing", size * 0.03 if dashed else size * 1000]],
                # On screen, labels keep off a solid line, as an angle's arc; dashed guides they may cross.
                "segment": None if dashed else (start, end),
                "dashed": dashed,
            }
        )

    def add_polyline(self, points: list[np.ndarray], width: float, color: tuple) -> None:
        """Add a solid line through points, as one drawing, width wide"""
        position, coord, indices = [], [], []
        for start, end in zip(points, points[1:]):
            length = np.linalg.norm(end - start)
            if not length:
                continue
            for axis in self.get_perpendicular_axes((end - start) / length):
                n = len(position)
                position += [start + width * axis, start - width * axis, end + width * axis, end - width * axis]
                coord += [(1, 0, 0), (-1, 0, 0), (1, 0, 0), (-1, 0, 0)]
                indices += [(n, n + 1, n + 2), (n + 1, n + 3, n + 2)]
        if not position:
            return
        self.info.append(
            {
                "shader": self.shader.new("DASHED LINE"),
                "args": {"position": position, "coord": coord},
                "indices": indices,
                # Never dashed, as no coord runs along it.
                "uniforms": [["color", color], ["spacing", 1.0]],
            }
        )

    def get_imperfections(self) -> None:
        """Draw the structure as a load combination shown is analysed to second order: inclined by its sway and its
        imperfection groups' curve members bowed, magnified by Imperfection Scale, else fitted to be seen.

        Sway moves each point by the inclination times its height above the lowest support, or the lowest point
        without supports. A bow moves the points of a member by BowRatio times its length times sin(pi t) along its
        section axis, t the point's place along the line between its ends, which do not move."""
        props = tool.Structural.get_structural_props()
        if props.activity_type != "Action":
            return
        ifc_file = tool.Ifc.get()
        try:
            group = ifc_file.by_id(int(props.load_group_to_show))
        except (ValueError, RuntimeError):
            return
        if not (imperfections := tool.Structural.get_imperfections(group)):
            return
        lean = np.array((*imperfections["sway"], 0.0))
        bows: dict[ifcopenshell.entity_instance, list[tuple[float, int]]] = {}
        for bow in imperfections["bows"]:
            for member in bow["members"]:
                bows.setdefault(member, []).append((bow["ratio"], bow["axis"]))
        if not lean.any() and not bows:
            return

        # The items of the analysis models the combination loads, else of the one being edited, else all.
        models = [m for m in ifc_file.by_type("IfcStructuralAnalysisModel") if group in (m.LoadedBy or ())]
        if not models and (model := tool.Structural.get_current_structural_analysis_model()):
            models = [model]
        if models:
            items = {i for m in models for i in ifcopenshell.util.structural.get_model_items(m)}
        else:
            items = set(ifc_file.by_type("IfcStructuralItem"))
        meshes = {}
        for item in sorted(items, key=lambda i: i.id()):
            obj = tool.Ifc.get_object(item)
            if isinstance(obj, bpy.types.Object) and obj.type == "MESH" and obj.data.vertices:
                meshes[item] = (obj, [np.array(obj.matrix_world @ v.co) for v in obj.data.vertices])
        points = [p for _, vertices in meshes.values() for p in vertices]
        if not points:
            return
        supports = [
            p
            for item, (_, vertices) in meshes.items()
            if item.is_a("IfcStructuralConnection") and item.AppliedCondition
            for p in vertices
        ]
        base = min(p[2] for p in supports or points)

        # Each member's lines, as points and how far each moves.
        lines: list[tuple[bpy.types.Object, list[np.ndarray], list[np.ndarray]]] = []
        for item, (obj, vertices) in meshes.items():
            edges = [(vertices[a], vertices[b]) for a, b in (e.vertices for e in obj.data.edges)]
            if item.is_a("IfcStructuralCurveMember") and item in bows:
                rotation = self.get_curve_member_rotation(item)
                if rotation is None:
                    continue
                x = rotation[:, 0]
                # Section axis 1 along the local z, 2 = x cross 1, as the analysis has them.
                axes = {1: rotation[:, 2], 2: np.cross(x, rotation[:, 2])}
                start = min(vertices, key=lambda p: p @ x)
                end = max(vertices, key=lambda p: p @ x)
                length = np.linalg.norm(end - start)
                if not length:
                    continue
                along = (end - start) / length

                def move(p: np.ndarray) -> np.ndarray:
                    t = min(max((p - start) @ along / length, 0.0), 1.0)
                    bow = sum(ratio * length * axes[axis] for ratio, axis in bows[item])
                    return lean * (p[2] - base) + bow * math.sin(math.pi * t)

                for a, b in edges:
                    line = [a + (b - a) * t for t in np.linspace(0.0, 1.0, 17)]
                    lines.append((obj, line, [move(p) for p in line]))
            elif lean.any() and (item.is_a("IfcStructuralCurveMember") or item.is_a("IfcStructuralSurfaceMember")):
                # Sway keeps straight lines straight.
                for a, b in edges:
                    lines.append((obj, [a, b], [lean * (a[2] - base), lean * (b[2] - base)]))
        largest = max((np.linalg.norm(m) for _, _, moves in lines for m in moves), default=0.0)
        if not largest:
            return
        extent = float(np.max(np.ptp(np.array(points), axis=0)))
        # Fitted, the largest move is drawn a twentieth of the structure's size.
        scale = props.imperfection_scale or (0.05 * extent / largest if extent else 1.0)

        color = (1.0, 0.45, 0.0, 2.0)  # Alpha 2, as the shader halves it.
        width = 0.006
        for obj, line, moves in lines:
            self.tag_new_entries(obj)
            self.add_polyline([p + m * scale for p, m in zip(line, moves)], width, color)
        for item in bows:
            if item not in meshes:
                continue
            obj, vertices = meshes[item]
            self.tag_new_entries(obj)
            middle = sum(vertices) / len(vertices)
            label = ", ".join(f"Bow {self.get_ratio_label(r)} L, axis {a}" for r, a in bows[item])
            self.text_info.append({"position": middle, "text": label, "color": color, "away": np.array((0, 0, 1.0))})
        self.tag_new_entries(None)
        top = max(points, key=lambda p: p[2])
        sway = [f"{self.get_ratio_label(v)} {axis}" for v, axis in zip(lean, "xy") if v]
        label = (f"Sway {', '.join(sway)}; " if sway else "") + f"imperfections drawn \u00d7{scale:.3g}"
        self.text_info.append(
            {"position": top + lean * (top[2] - base) * scale, "text": label, "color": color, "away": lean + (0, 0, 1)}
        )

    def get_ratio_label(self, ratio: float) -> str:
        """A ratio as 1/n when it is one, as imperfections often are"""
        if ratio and abs(1 / ratio - round(1 / ratio)) < 1e-6 * abs(1 / ratio):
            return f"{'-' if ratio < 0 else ''}1/{abs(round(1 / ratio))}"
        return f"{ratio:g}"

    def get_point_moment_args(self, moments: Iterable, location: np.ndarray, rotation: np.ndarray) -> None:
        """get the args to the point shader for the X, Y and Z moments at a point"""
        location = np.array(location)
        directions: list[tuple[npt.NDArray, npt.NDArray]] = [
            (np.array((0, 1, 0)), np.array((0, 0, 1))),
            (np.array((1, 0, 0)), np.array((0, 0, 1))),
            (np.array((1, 0, 0)), np.array((0, 1, 0))),
        ]
        if tool.Structural.get_structural_props().reference_frame == "LOCAL_COORDS":
            directions = [(rotation @ a, rotation @ b) for a, b in directions]
        colors = [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)]

        for moment, (direction, d2), color in zip(moments, directions, colors):
            d1 = -(direction * moment)
            # A moment too small to give a direction, as the 1e-308 RFEM writes for unset components, is none.
            if not (length := np.linalg.norm(d1)):
                continue
            d1 = d1 / length
            self.info.append(
                {
                    "shader": self.shader.new("SINGLE MOMENT"),
                    "args": {
                        "position": [location - d2, location + d1 + d2, location - d1 + d2],
                        "coord": [(-1, 0, 0), (1, 1, 0), (1, -1, 0)],
                    },
                    "indices": [(0, 1, 2)],
                    "uniforms": [["color", color]],
                }
            )
            decimals = tool.Structural.get_structural_props().force_decimals
            self.text_info.append(
                {
                    "position": location + 0.25 * (d1 + d2),
                    "text": f"{moment:.{decimals}f} {self.moment_unit}",
                    "color": color,
                }
            )

    def get_point_loads_values(
        self, activity_list: list[tuple[ifcopenshell.entity_instance, float]], element_rotation_matrix: np.ndarray
    ) -> np.ndarray:
        """returns a numpy array with the sum of the point load values"""
        result_list = np.zeros(6)
        attr_list = ["ForceX", "ForceY", "ForceZ", "MomentX", "MomentY", "MomentZ"]
        for item in activity_list:
            activity = item[0]
            factor = item[1]
            load = activity.AppliedLoad
            preview = self.preview.get(load.id()) if load else None
            values = {attr: preview.get(attr) if preview is not None else getattr(load, attr, 0) for attr in attr_list}
            temp = np.zeros(6)
            for i, attr in enumerate(attr_list):
                temp[i] += (values[attr] or 0) * factor
            transform_3 = self.get_activity_transform_matrix(activity, element_rotation_matrix)
            transform_6 = np.zeros((6, 6))
            transform_6[0:3, 0:3] = transform_3
            transform_6[3:6, 3:6] = transform_3
            result_list += transform_6 @ temp

        return result_list

    def get_linear_loads(self) -> None:
        position = []
        indices = []
        sin_quad_lin = []
        coords_for_shader = []
        color = []
        info = []
        maxforce = 0
        # Labels are placed once the largest load is known, as the shader scales every diagram by it.
        labels: list[tuple[dict, Vector, Vector]] = []
        line_load_pickables: list[tuple[dict, list[tuple[Vector, Vector]]]] = []

        list_of_curve_members = self.curve_members
        for value in list_of_curve_members.values():
            member = value["member"]
            self.tag_new_entries(tool.Ifc.get_object(member))
            activity_list = value["activities"]
            if len(activity_list) == 0:
                continue

            blender_object = tool.Ifc.get_object_by_identifier(getattr(member, "GlobalId", None))
            if not blender_object or not blender_object.data or len(blender_object.data.vertices) < 2:
                continue

            start_co = blender_object.matrix_world @ blender_object.data.vertices[0].co
            end_co = blender_object.matrix_world @ blender_object.data.vertices[1].co
            x_axis = Vector(end_co - start_co).normalized()
            rotation = self.get_curve_member_rotation(member)
            if rotation is None:
                continue
            y_axis = Vector(rotation[:, 1]).normalized()
            z_axis = Vector(rotation[:, 2]).normalized()

            props = tool.Structural.get_structural_props()
            reference_frame = props.reference_frame
            is_local = reference_frame == "LOCAL_COORDS"
            x_match = abs(Vector((1, 0, 0)).dot(x_axis)) > 0.99
            y_match = abs(Vector((0, 1, 0)).dot(x_axis)) > 0.99
            z_match = abs(Vector((0, 0, 1)).dot(x_axis)) > 0.99
            direction_dict = {
                "fx": y_axis + z_axis if is_local else Vector((1, 0, 0)) if not x_match else Vector((0, 1, 1)),
                "fy": y_axis if is_local else Vector((0, 1, 0)) if not y_match else Vector((1, 0, 1)),
                "fz": z_axis if is_local else Vector((0, 0, 1)) if not z_match else Vector((1, 1, 0)),
                "mx": z_axis - y_axis if is_local or x_match else Vector((1, 0, 0)).cross(x_axis),
                "my": (
                    z_axis
                    if is_local
                    else Vector((-1, 0, 1))
                    if y_match
                    else Vector((0, 1, 0)).cross(x_axis).normalized()
                ),
                "mz": (
                    y_axis
                    if is_local
                    else Vector((-1, 1, 0))
                    if z_match
                    else Vector((0, 0, 1)).cross(x_axis).normalized()
                ),
            }
            match_dict = {"fx": x_match or is_local, "fy": y_match, "fz": z_match}
            # Loads drawn on their own are drawn as given, and those per projected length are labelled so.
            unit_suffixes = {}
            member_length = Vector(end_co - start_co).length
            processed_loads = self.process_total_linear_loads(activity_list, rotation, member_length)
            linear_loads = processed_loads["linear loads"]
            keys = ["fx", "fy", "fz", "mx", "my", "mz"]
            if linear_loads is None or props.force_display == "COMPONENTS":
                maxforce = max(maxforce, processed_loads["max linear load"])
            else:
                # Each applied load is drawn on its own, along its resultant, as are point forces. Their sum, by
                # components, is shown on request only: components overlap along a member. The scale is of what
                # is drawn, not of that sum, so that a load keeps its length as others on the member turn.
                keys = keys[3:]
                maxforce = max([maxforce] + [self.get_largest_load(linear_loads[key]) for key in keys])
                for i, item in enumerate(activity_list):
                    own = self.process_total_linear_loads([item], rotation, member_length, per_true_length=False)
                    suffix = " projected" if ifcopenshell.util.structural.is_projected(item[0]) else ""
                    if (own_loads := own["linear loads"]) is None:
                        continue
                    if not (resolved := self.resolve_linear_forces(own_loads)):
                        # Its direction changes along the member: by components.
                        for base in ("fx", "fy", "fz"):
                            key = f"{base}:{i}"
                            linear_loads[key] = own_loads[base]
                            maxforce = max(maxforce, self.get_largest_load(own_loads[base]))
                            direction_dict[key], match_dict[key] = direction_dict[base], match_dict[base]
                            unit_suffixes[key] = suffix
                            keys.append(key)
                        continue
                    direction, resultant, largest = resolved
                    # The direction is in the reference frame shown: in Blender's axes, the member's own if local.
                    direction = Vector(rotation @ direction if is_local else direction).normalized()
                    if direction.dot(x_axis) < 0 and abs(direction.dot(x_axis)) > 0.99:
                        direction, resultant = -direction, self.negate_load(resultant)
                    axial = abs(direction.dot(x_axis)) > 0.99
                    key = f"f:{i}"
                    linear_loads[key] = resultant
                    direction_dict[key] = y_axis + z_axis if axial else direction
                    match_dict[key] = axial
                    unit_suffixes[key] = suffix
                    maxforce = max(maxforce, largest)
                    keys.append(key)
            point_loads = processed_loads["discrete loads"]

            if len(point_loads) > 0:
                for item in point_loads:
                    for sub_item in item:
                        pos = sub_item["pos"]
                        values = sub_item["values"]
                        pos_vector = start_co + x_axis * pos
                        self.draw_point_forces([np.array(values[:3])], pos_vector, rotation)
                        self.get_point_moment_args(values[3:], pos_vector, rotation)
            if linear_loads is None:
                continue

            for key in keys:
                polyline = linear_loads[key]["polyline"]
                sinus = linear_loads[key]["sinus"]
                quadratic = linear_loads[key]["quadratic"]
                constant = linear_loads[key]["constant"]
                direction = direction_dict[key]
                color_axis = (0, 0, 1, 1)
                if key.startswith("f:"):
                    color_axis = (1, 1, 1, 1)  # As the resultant of point forces.
                elif "x" in key:
                    color_axis = (1, 0, 0, 1)
                if "y" in key:
                    color_axis = (0, 1, 0, 1)

                if "f" in key:
                    unit = self.linear_force_unit + unit_suffixes.get(key, "")
                    if match_dict[key]:
                        shader = self.shader.new("PARALLEL DISTRIBUTED FORCE")
                    else:
                        shader = self.shader.new("PERPENDICULAR DISTRIBUTED FORCE")
                else:
                    unit = self.linear_moment_unit
                    shader = self.shader.new("DISTRIBUTED MOMENT")

                # The applied load this drawing is of, if it is of one: each drawn on its own is, by its index in the
                # member's list; a sum is only when the member has one.
                if ":" in key:
                    picked_activity = activity_list[int(key.split(":")[1])][0]
                else:
                    picked_activity = activity_list[0][0] if len(activity_list) == 1 else None

                counter = 0
                for i in range(len(polyline) - 1):
                    current = Vector(polyline[i] + [0])
                    nextitem = Vector(polyline[i + 1] + [0])

                    if any([current.y, nextitem.y, constant, quadratic, sinus]):
                        negative = -1 * direction + start_co + x_axis * current.x
                        positive = direction + start_co + x_axis * current.x
                        position.append(negative)
                        coords_for_shader.append((current.x, 1.0, member_length))
                        sin_quad_lin.append((sinus, quadratic, current.y + constant))
                        color.append(color_axis)

                        x = current.x / member_length
                        func = sin(x * 3.1416) * sinus + (-4.0 * x * x + 4.0 * x) * quadratic + constant + current.y
                        if func:
                            label = {"text": f"{func:.{props.force_decimals}f} {unit}"}
                            self.text_info.append(label)
                            labels.append((label, start_co + x_axis * current.x, direction * func))

                        position.append(positive)
                        coords_for_shader.append((current[0], -1.0, member_length))
                        sin_quad_lin.append((sinus, quadratic, current.y + constant))
                        color.append(color_axis)

                        indices.append((0 + counter, 1 + counter, 2 + counter))
                        indices.append((3 + counter, 2 + counter, 1 + counter))
                        if i == len(polyline) - 2:
                            negative = -1 * direction + start_co + x_axis * nextitem.x
                            positive = direction + start_co + x_axis * nextitem.x
                            position.append(negative)
                            coords_for_shader.append((nextitem.x, 1.0, member_length))
                            sin_quad_lin.append((sinus, quadratic, nextitem.y + constant))
                            color.append(color_axis)

                            x = nextitem.x / member_length
                            func = (
                                sin(x * 3.1416) * sinus + (-4.0 * x * x + 4.0 * x) * quadratic + constant + nextitem.y
                            )
                            if func:
                                label = {"text": f"{func:.{props.force_decimals}f} {unit}"}
                                self.text_info.append(label)
                                labels.append((label, start_co + x_axis * nextitem.x, direction * func))

                            position.append(positive)
                            coords_for_shader.append((nextitem.x, -1.0, member_length))
                            sin_quad_lin.append((sinus, quadratic, nextitem.y + constant))
                            color.append(color_axis)

                        counter += 2
                if position:
                    self.info.append(
                        {
                            "shader": shader,
                            "args": {
                                "position": position,
                                "sin_quad_lin_forces": sin_quad_lin,
                                "coord": coords_for_shader,
                            },
                            "indices": indices,
                            "uniforms": [["color", color_axis], ["spacing", 0.2], ["maxload", maxforce]],
                        }
                    )
                    if picked_activity is not None:
                        # Its outline is scaled once the largest load drawn is known, below.
                        outline = self.get_line_load_outline(
                            linear_loads[key], start_co, x_axis, direction, member_length
                        )
                        pickable = self.add_load_pickable(picked_activity, [], [(start_co, end_co)])
                        line_load_pickables.append((pickable, outline))
                position = []
                sin_quad_lin = []
                coords_for_shader = []
                indices = []
            for info in self.info:
                for uniform in info["uniforms"]:
                    if uniform[0] == "maxload":
                        uniform[1] = maxforce
                        break
        # Line loads are picked along their outline, where their values are labelled, at the scale of the largest.
        for pickable, outline in line_load_pickables:
            points = [base - offset / maxforce for base, offset in outline] if maxforce else []
            pickable["segments"] = list(zip(points[:-1], points[1:]))
            if points:
                pickable["tail"], pickable["tip"] = points[0], points[-1]

        for label, base, offset in labels:
            label["position"] = base - offset / maxforce

    def add_load_pickable(self, activity: ifcopenshell.entity_instance, segments: list, edges: list = ()) -> dict:
        """Make the drawing just added pickable as its applied load, along segments, anywhere on them: hovered, it
        highlights, and clicked, it opens Edit Structural Load, as a point force's arrow does. Edges are those of the
        item it stands off, whose clicks stay the item's where the drawing is no nearer, as when a load is small"""
        start, end = segments[0] if segments else (np.zeros(3), np.zeros(3))
        pickable = {"activity": activity.id(), "info": len(self.info) - 1, "segments": segments}
        pickable |= {"tail": start, "tip": end, "anywhere": True, "edges": list(edges)}
        self.pickables.append(pickable)
        return pickable

    def get_line_load_outline(
        self,
        load: LoadByDirection,
        start: Vector,
        x_axis: Vector,
        direction: Vector,
        member_length: float,
        steps: int = 16,
    ) -> list[tuple[Vector, Vector]]:
        """Points along a line load's drawing, which spans its polyline, where its values are labelled: each a point
        on the member, and the offset from it to the load's edge before scaling, as the labels are placed"""
        polyline = load["polyline"]
        if not polyline:
            return []
        first, last = float(polyline[0][0]), float(polyline[-1][0])
        xs = sorted({float(x) for x, _ in polyline} | {first + (last - first) * i / steps for i in range(steps + 1)})
        outline = []
        for x in xs:
            value = float(np.interp(x, [p[0] for p in polyline], [p[1] for p in polyline]))
            t = x / member_length if member_length else 0.0
            func = sin(t * 3.1416) * load["sinus"] + (-4.0 * t * t + 4.0 * t) * load["quadratic"]
            func += load["constant"] + value
            outline.append((start + x_axis * x, direction * func))
        return outline

    def get_temperature_loads(self) -> None:
        props = tool.Structural.get_structural_props()
        decimals = getattr(props, "force_decimals", 2)
        unit = getattr(self, "temperature_unit", "K")

        def _sum_temperature(activity_list):
            dt_const, dt_y, dt_z = 0.0, 0.0, 0.0
            found = False
            for activity, factor in activity_list:
                load = getattr(activity, "AppliedLoad", None)
                if not load or not load.is_a("IfcStructuralLoadTemperature"):
                    continue
                found = True
                dt_const += (getattr(load, "DeltaTConstant", None) or 0.0) * factor
                dt_y += (getattr(load, "DeltaTY", None) or 0.0) * factor
                dt_z += (getattr(load, "DeltaTZ", None) or 0.0) * factor
            return found, dt_const, dt_y, dt_z

        def _format_temp_label(dt_const: float, dt_y: float, dt_z: float) -> str:
            parts = []
            if dt_const or (not dt_y and not dt_z):
                parts.append(f"ΔT={dt_const:+.{decimals}f} {unit}")
            if dt_y:
                parts.append(f"ΔTy={dt_y:+.{decimals}f} {unit}")
            if dt_z:
                parts.append(f"ΔTz={dt_z:+.{decimals}f} {unit}")
            return ", ".join(parts)

        def _temp_color(dt_const: float) -> tuple[float, float, float, float]:
            if dt_const < 0:
                return (0.1, 0.6, 1.0, 1.0)
            return (1.0, 0.4, 0.1, 1.0)

        for value in self.curve_members.values():
            member = value["member"]
            self.tag_new_entries(tool.Ifc.get_object(member))
            found, dt_const, dt_y, dt_z = _sum_temperature(value["activities"])
            if not found or not any((dt_const, dt_y, dt_z)):
                continue
            blender_object = tool.Ifc.get_object_by_identifier(getattr(member, "GlobalId", None))
            if not blender_object or not blender_object.data or len(blender_object.data.vertices) < 2:
                continue
            start_co = blender_object.matrix_world @ blender_object.data.vertices[0].co
            end_co = blender_object.matrix_world @ blender_object.data.vertices[1].co
            member_length = (end_co - start_co).length
            rotation = self.get_curve_member_rotation(member)
            z_dir = Vector(rotation[:, 2]).normalized() if rotation is not None else Vector((0.0, 0.0, 1.0))
            offset = z_dir * 0.15
            color = _temp_color(dt_const)
            self.add_dashed_line(
                np.array(start_co + offset),
                np.array(end_co + offset),
                max(member_length, 1.0),
                color,
                dashed=True,
            )
            midpoint = (start_co + end_co) / 2.0 + offset
            self.text_info.append(
                {
                    "position": midpoint,
                    "text": _format_temp_label(dt_const, dt_y, dt_z),
                    "color": color,
                }
            )

        for value in self.surface_members.values():
            member = value["member"]
            self.tag_new_entries(tool.Ifc.get_object(member))
            found, dt_const, dt_y, dt_z = _sum_temperature(value["activities"])
            if not found or not any((dt_const, dt_y, dt_z)):
                continue
            blender_object = tool.Ifc.get_object_by_identifier(getattr(member, "GlobalId", None))
            if not blender_object or not blender_object.data or not len(blender_object.data.vertices):
                continue
            verts = [blender_object.matrix_world @ v.co for v in blender_object.data.vertices]
            centroid = sum(verts, Vector((0.0, 0.0, 0.0))) / len(verts)
            self.text_info.append(
                {
                    "position": centroid,
                    "text": _format_temp_label(dt_const, dt_y, dt_z),
                    "color": _temp_color(dt_const),
                }
            )

        for value in self.point_members.values():
            member = value["member"]
            self.tag_new_entries(tool.Ifc.get_object(member))
            found, dt_const, dt_y, dt_z = _sum_temperature(value["activities"])
            if not found or not any((dt_const, dt_y, dt_z)):
                continue
            blender_object = tool.Ifc.get_object_by_identifier(getattr(member, "GlobalId", None))
            if not blender_object:
                continue
            self.text_info.append(
                {
                    "position": blender_object.matrix_world.translation.copy(),
                    "text": _format_temp_label(dt_const, dt_y, dt_z),
                    "color": _temp_color(dt_const),
                }
            )

    def resolve_linear_forces(
        self, linear_loads: dict[str, LoadByDirection]
    ) -> Union[tuple[np.ndarray, LoadByDirection, float], None]:
        """The force components of a line load as one load along their resultant, if they keep one direction along
        the member, as a uniform load always does.

        :return: The resultant's unit direction in the reference frame of the components, the load along it, and its
            largest magnitude; or None if there is no force or its direction varies along the member.
        """
        forces = [linear_loads[key] for key in ("fx", "fy", "fz")]
        terms = {
            term: np.array([force[term] for force in forces], dtype=float)
            for term in ("constant", "quadratic", "sinus")
        }
        points = next((force["polyline"] for force in forces if force["polyline"]), [])
        polylines = [force["polyline"] or [[pos, 0.0] for pos, _ in points] for force in forces]
        if any(len(polyline) != len(points) for polyline in polylines):
            return None
        vectors = [np.array([polyline[i][1] for polyline in polylines]) for i in range(len(points))]
        candidates = [v for v in list(terms.values()) + vectors if np.linalg.norm(v) > 1e-9]
        if not candidates:
            return None
        direction = candidates[0] / np.linalg.norm(candidates[0])
        if any(np.linalg.norm(np.cross(v, direction)) > 1e-6 * np.linalg.norm(v) for v in candidates):
            return None
        resultant: LoadByDirection = {
            "constant": float(terms["constant"] @ direction),
            "quadratic": float(terms["quadratic"] @ direction),
            "sinus": float(terms["sinus"] @ direction),
            "polyline": [[pos, float(v @ direction)] for (pos, _), v in zip(points, vectors)],
        }
        return direction, resultant, self.get_largest_load(resultant)

    def get_largest_load(self, load: LoadByDirection) -> float:
        """The largest magnitude of a line load along one direction, as the drawing's scale takes it"""
        total = load["constant"] + load["quadratic"] + load["sinus"]
        return max([abs(total + value) for _, value in load["polyline"]] or [abs(total)])

    def negate_load(self, load: LoadByDirection) -> LoadByDirection:
        """The same load in the opposite direction"""
        return {
            "constant": -load["constant"],
            "quadratic": -load["quadratic"],
            "sinus": -load["sinus"],
            "polyline": [[pos, -value] for pos, value in load["polyline"]],
        }

    def process_total_linear_loads(
        self,
        activity_list: list[tuple[ifcopenshell.entity_instance, float]],
        element_rotation_matrix: np.ndarray,
        member_length: float,
        per_true_length: bool = True,
    ) -> ProcessedLoad:
        """returns a dict with total values for applied loads in each direction
        along with the maximum value for the loads in the member and the discrete loads applied

        per_true_length: as for parse_linear_loads_to_dict
        """
        loads_dict = self.parse_linear_loads_to_dict(activity_list, element_rotation_matrix, per_true_length)
        const = loads_dict["constant force"]
        quad = loads_dict["quadratic force"]
        sinus = loads_dict["sinus force"]
        loads = loads_dict["linear load configuration"]
        unique_list = self.getuniquepositionlist(loads)
        final_list = []
        distributed_loads = None
        max_load = 0
        for pos in unique_list:
            value = self.get_before_and_after(pos, loads)
            if value["before"] == value["after"]:
                final_list.append([pos] + value["before"])
            else:
                final_list.append([pos] + value["before"])
                final_list.append([pos] + value["after"])

        if len(final_list) == 0 and any(const + quad + sinus):
            final_list.append([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            final_list.append([member_length, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

        elif len(final_list) > 0:
            if final_list[0][0] and any(
                const + quad + sinus
            ):  # if first item location is not 0 append an item at the zero
                final_list = [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]] + final_list
            else:
                del final_list[0]
            if abs(final_list[-1][0] - member_length) > 0.01 and any(const + quad + sinus):
                final_list.append([member_length, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            else:
                del final_list[-1]
        if len(final_list) > 0:
            array = np.array(final_list)  # 7xn -> ["pos","fx","fy","fz","mx","my","mz"]
            keys = ["fx", "fy", "fz", "mx", "my", "mz"]
            distributed_loads = {
                "fx": {"constant": 0, "quadratic": 0, "sinus": 0, "polyline": []},
                "fy": {"constant": 0, "quadratic": 0, "sinus": 0, "polyline": []},
                "fz": {"constant": 0, "quadratic": 0, "sinus": 0, "polyline": []},
                "mx": {"constant": 0, "quadratic": 0, "sinus": 0, "polyline": []},
                "my": {"constant": 0, "quadratic": 0, "sinus": 0, "polyline": []},
                "mz": {"constant": 0, "quadratic": 0, "sinus": 0, "polyline": []},
            }
            max_load = 0
            for component, key in enumerate(keys):
                if any([sinus[component], quad[component], const[component]]) or any(
                    item for item in array[:, component + 1]
                ):
                    polyline = []
                    for currentitem in final_list:
                        polyline.append([currentitem[0], currentitem[component + 1]])
                        max_load = max(
                            max_load,
                            abs(sinus[component] + quad[component] + const[component] + currentitem[component + 1]),
                        )
                    inner_dict = distributed_loads[key]
                    inner_dict["constant"] = const[component]
                    inner_dict["quadratic"] = quad[component]
                    inner_dict["sinus"] = sinus[component]
                    inner_dict["polyline"] = polyline
                    distributed_loads[key] = inner_dict

        return {
            "linear loads": distributed_loads,
            "max linear load": max_load,
            "discrete loads": loads_dict["point load configuration"],
        }

    def getuniquepositionlist(self, load_config_list: list[list[LoadConfigItem]]) -> list[float]:
        """return an ordereded list of unique locations based on the load configuration list
        ex: load_config_list = [[{"pos":1.0,...},{"pos":3.0,...}],
                                [{"pos":2.0,...},{"pos":3.0,...}],
                                [{"pos":1.5,...},{"pos":2.5,...}]]
                return = [1.0, 1.5, 2.0, 2.5, 3.0]
        """
        unique = []
        for config in load_config_list:
            for info in config:
                if info["pos"] in unique:
                    continue
                unique.append(info["pos"])
        unique.sort()
        return unique

    def interp1d(self, l1: list[float], l2: list[float], pos: float) -> float:
        """1d linear interpolation for the vector components"""
        fac = (l2[1] - l1[1]) / (l2[0] - l1[0])
        v = l1[1] + fac * (pos - l1[0])
        return v

    def interpolate(
        self, pos: float, loadinfo: list[LoadConfigItem], start: int, end: int, key: Literal["load values"]
    ) -> np.ndarray:
        """interpolate the result vectors between load poits"""
        result = np.zeros(6)
        for i in range(6):
            value1 = [loadinfo[start]["pos"], loadinfo[start][key][i]]  # [position, force_component]
            value2 = [loadinfo[end]["pos"], loadinfo[end][key][i]]  #      [position, force_component]
            result[i] = self.interp1d(value1, value2, pos)  #             interpolated [position, force_component]
        return result

    def get_before_and_after(self, pos: float, load_config_list: list[list[LoadConfigItem]]) -> dict[str, list[float]]:
        """get total values for forces and moments before and after the position
        example:
            pos = 2.0
            load_config_list = [[{"pos":1.0,  "descr":"start, "load values":[1,0,0,0,0,0]},
                                 {"pos":3.0,  "descr":"end, "load values":[3,0,0,0,0,0]}],
                                [{"pos":2.0,  "descr":"start, "load values":[1,0,0,0,0,0]},
                                 {"pos":3.0,  "descr":"end, "load values":[1,0,0,0,0,0]}],
                                [{"pos":1.5,  "descr":"start, "load values":[1,0,0,0,0,0]},
                                 {"pos":2.5,  "descr":"end, "load values":[1,0,0,0,0,0]}],
            return = {
                        "before": [3,0,0,0,0,0],  ->(fx, fy, fz, mx, my, mz)
                        " after": [4,0,0,0,0,0]   ->(fx, fy, fz, mx, my, mz)
                    }
        """
        load_before = np.zeros(6)
        load_after = np.zeros(6)

        for config in load_config_list:
            if pos < config[0]["pos"] or pos > config[-1]["pos"]:
                continue
            start = 0
            end = len(config) - 1
            while end - start > 0:
                if pos < config[start]["pos"] or pos > config[end]["pos"]:
                    break
                if config[start]["pos"] == pos:
                    if config[start]["descr"] in ["start", "middle"]:
                        load_after += config[start]["load values"]

                    elif config[start]["descr"] in ["end", "middle"]:
                        load_before += config[start]["load values"]

                elif config[end]["pos"] == pos:
                    if config[end]["descr"] in ["start", "middle"]:
                        load_after += config[end]["load values"]

                    elif config[end]["descr"] in ["end", "middle"]:
                        load_before += config[end]["load values"]

                elif end - start == 1:
                    load_before += self.interpolate(pos, config, start, end, "load values")
                    load_after += self.interpolate(pos, config, start, end, "load values")
                start += 1
                end -= 1
        return_value = {"before": load_before.tolist(), "after": load_after.tolist()}
        return return_value

    def parse_linear_loads_to_dict(
        self,
        activity_list: list[tuple[ifcopenshell.entity_instance, float]],
        element_rotation_matrix: np.ndarray,
        per_true_length: bool = True,
    ) -> ParsedLoad:
        """
        get load list
        per_true_length: whether forces given per projected length are turned into forces per true length of the
                        member, as they must be to be added to others; otherwise they are as given
        activity_list: list of IfcStructuralCurveAction or IfcStructuralCurveReaction
                        applied in the structural curve member
        global_to_local: transformation matrix from global coordinates to local coordinetes
        return: dict{
                    "constant force": (fx,fy,fz,mx,my,mz),	-> sum of linear loads applied with
                                                                constant distribution
                    "quadratic force": (fx,fy,fz,mx,my,mz),	-> sum of linear loads applied with
                                                                quadratic distribution
                    "sinus force": (fx,fy,fz,mx,my,mz),		-> sum of linear loads applied with
                                                                sinus distribution
                    "linear load configuration": list				-> list of load configurations for linear
                                                                and polyline distributions of linear loads
                    }
        description of "linear load configuration":
        list[							-> one item (list)for each IfcStructuralCurveAction applied in the member
                                            with IfcStructuralLoadConfiguration as the applied load
            list[						-> one item (dict) for each item found in the
                                            Locations attribute of IfcLoadConfiguration
                dict{
                    "pos": float,		-> local position along curve length
                    "descr": string,	-> describe if the item is at the start, middle or end of the list
                    "load values": Array,	-> linear force applied at that point
                    }
                ]
            ]
        """
        constant = np.zeros(6)
        quadratic = np.zeros(6)
        sinus = np.zeros(6)
        linear_load_configurations = []
        point_load_configurations = []

        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get(), "LENGTHUNIT")

        def get_load_values(load, transform_matrix, factor=1.0, activity=None):
            result = np.zeros(6)
            keys = ["LinearForceX", "LinearForceY", "LinearForceZ", "LinearMomentX", "LinearMomentY", "LinearMomentZ"]
            for i, key in enumerate(keys):
                value = 0 if getattr(load, key, 0) is None else getattr(load, key, 0)
                result[i] += value * factor
            if activity is not None and per_true_length:
                result[:3] *= ifcopenshell.util.structural.get_true_length_factor(
                    activity, result[:3], element_rotation_matrix[:, 0]
                )
            return transform_matrix @ result

        for item in activity_list:
            activity = item[0]
            factor = item[1]
            load = activity.AppliedLoad

            transform_3by3 = self.get_activity_transform_matrix(activity, element_rotation_matrix)
            transform_6by6 = np.zeros((6, 6))
            transform_6by6[0:3, 0:3] = transform_3by3
            transform_6by6[3:6, 3:6] = transform_3by3

            # values for linear loads
            if load.is_a("IfcStructuralLoadConfiguration"):
                locations = getattr(load, "Locations", [])
                values = [l for l in getattr(load, "Values", None) if l.is_a() == "IfcStructuralLoadLinearForce"]
                config_list = []
                for i, l in enumerate(values):
                    load_values = get_load_values(l, transform_6by6, factor, activity)
                    if i == 0:
                        descr = "start"
                    elif i == len(values) - 1:
                        descr = "end"
                    else:
                        descr = "middle"
                    config_list.append(
                        {"pos": locations[i][0] * unit_scale, "descr": descr, "load values": load_values}
                    )
                linear_load_configurations.append(config_list)

                # load configurations with point loads
                values = [l for l in getattr(load, "Values", None) if l.is_a() == "IfcStructuralLoadSingleForce"]
                attr_list = ["ForceX", "ForceY", "ForceZ", "MomentX", "MomentY", "MomentZ"]
                config_list = []
                for i, val in enumerate(values):
                    result_list = [0, 0, 0, 0, 0, 0]
                    for j, attr in enumerate(attr_list):
                        value = 0 if getattr(val, attr, 0) is None else getattr(val, attr, 0)
                        result_list[j] += value * factor
                    result_list = (transform_6by6 @ np.array(result_list)).tolist()
                    config_list.append({"pos": locations[i][0] * unit_scale, "values": result_list})
                point_load_configurations.append(config_list)

            else:
                load_values = get_load_values(load, transform_6by6, factor, activity)
                if "CONST" == getattr(activity, "PredefinedType", None) or activity.is_a("IfcStructuralLinearAction"):
                    constant += load_values
                elif "PARABOLA" == getattr(activity, "PredefinedType", None):
                    quadratic += load_values
                elif "SINUS" == getattr(activity, "PredefinedType", None):
                    sinus += load_values
        return_value = {
            "constant force": constant.tolist(),
            "quadratic force": quadratic.tolist(),
            "sinus force": sinus.tolist(),
            "linear load configuration": linear_load_configurations,
            "point load configuration": point_load_configurations,
        }
        return return_value
