# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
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
#
# This file was generated with the assistance of an AI coding tool.

"""Edit the slope of pipe and duct segments that are already modelled.

A slope edit only ever moves things vertically: the layout in plan is preserved. It is first planned without
touching the model, so that an edit that cannot be resolved is refused as a whole."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import pi, radians, tan
from typing import TYPE_CHECKING, Literal, Union

import bpy
import ifcopenshell
import ifcopenshell.api.system
import ifcopenshell.util.element
import ifcopenshell.util.system
import ifcopenshell.util.unit
from mathutils import Matrix, Vector

import bonsai.tool as tool
from bonsai.bim.module.model.mep import MEPGenerator, _is_bend_fitting
from bonsai.bim.module.model.profile import MIN_MITRE_ANGLE, DumbProfileJoiner

# Segments steeper than this are risers or offsets. They are not part of the graded run.
MAX_RUN_SLOPE = 0.5
MIN_LENGTH = 0.01
TOLERANCE = 1e-5

Axis = tuple[Vector, Vector]


class SlopeError(Exception):
    """The slope cannot be edited without breaking the network."""


@dataclass
class Bend:
    """A parametric bend to recreate, because the angle between its segments changes."""

    fitting: ifcopenshell.entity_instance
    segments: list[ifcopenshell.entity_instance]
    lengths: list[float]
    radius: float


@dataclass
class SlopePlan:
    axes: dict[ifcopenshell.entity_instance, Axis] = field(default_factory=dict)
    """New start and end of the segments that are tilted, or stretched if they are vertical."""
    drops: dict[ifcopenshell.entity_instance, float] = field(default_factory=dict)
    """Vertical offset of the elements that are moved as they are."""
    bends: dict[ifcopenshell.entity_instance, Bend] = field(default_factory=dict)


def get_run(axis: Axis) -> float:
    """Horizontal length of an axis."""
    return (axis[1] - axis[0]).to_2d().length


def is_vertical(axis: Axis) -> bool:
    return get_run(axis) < (axis[1] - axis[0]).length * 1e-3


class SlopePlanner:
    """Work out how the network follows when the slope of ``segment`` changes.

    :param slope: Rise over run, from the start to the end of the segment.
    :param anchor: The end of the segment that keeps its elevation.
    :param scope: With "SEGMENT", whatever is beyond the free end is moved along. With "RUN", the segments
        beyond the free end also get the slope.
    """

    def __init__(
        self,
        segment: ifcopenshell.entity_instance,
        slope: float,
        anchor: Literal["START", "END"],
        scope: Literal["SEGMENT", "RUN"],
    ):
        self.segment = segment
        self.anchor = anchor
        self.scope = scope
        # The slope when moving away from the anchor.
        self.slope = slope if anchor == "START" else -slope
        self.plan = SlopePlan()
        self.visited: set[ifcopenshell.entity_instance] = {segment}

    def create_plan(self) -> SlopePlan:
        axis = self.get_axis(self.segment)
        if is_vertical(axis):
            raise SlopeError("A vertical segment has no slope to edit.")

        is_start = self.anchor == "START"
        port = self.get_segment_port(self.segment, at_start=is_start)
        pivot = axis[0 if is_start else 1]
        if neighbour := self.get_neighbour(port):
            # The anchored end stays in contact with its neighbour, which does not move.
            self.visited.add(neighbour)
            if other := self.get_segment_beyond_bend(neighbour, self.segment):
                self.visited.add(other)
                pivot = self.add_bend(neighbour, self.segment, other)
            elif neighbour.is_a("IfcFlowSegment"):
                pivot = self.get_joint(self.segment, neighbour, port)
            else:
                pivot = tool.System.get_port_world_position(port)
        self.tilt(self.segment, pivot, 0.0, is_reversed=not is_start)
        return self.plan

    def tilt(self, segment: ifcopenshell.entity_instance, pivot: Vector, drop: float, is_reversed: bool) -> None:
        """Slope a segment away from ``pivot``, which itself moves by ``drop``."""
        axis = self.get_axis(segment)
        near, far = reversed(axis) if is_reversed else axis
        direction = (far - near).to_2d().normalized()

        def move(point: Vector) -> Vector:
            run = (point - pivot).to_2d().dot(direction)
            return Vector((point.x, point.y, pivot.z + drop + run * self.slope))

        self.plan.axes[segment] = (move(axis[0]), move(axis[1]))
        port = self.get_segment_port(segment, at_start=is_reversed)
        if not (neighbour := self.get_neighbour(port)):
            return
        if other := self.get_segment_beyond_bend(neighbour, segment):
            self.visit(neighbour)
            joint = self.add_bend(neighbour, segment, other)
            self.follow(other, neighbour, joint, move(joint).z - joint.z)
            return
        if neighbour.is_a("IfcFlowSegment"):
            joint = self.get_joint(segment, neighbour, port)
        else:
            joint = tool.System.get_port_world_position(port)
        self.follow(neighbour, segment, joint, move(joint).z - joint.z)

    def follow(
        self,
        element: ifcopenshell.entity_instance,
        previous: ifcopenshell.entity_instance,
        joint: Vector,
        drop: float,
    ) -> None:
        """Keep ``element`` in contact with ``previous``, whose joint moves by ``drop``."""
        self.visit(element)
        is_moved = abs(drop) > TOLERANCE

        if not element.is_a("IfcFlowSegment"):
            if is_moved and not element.is_a("IfcFlowFitting"):
                raise SlopeError(
                    f"{element.is_a()}/{element.Name} would have to move by {drop:.3f} m. "
                    "Anchor the end of the segment on its side, or disconnect it first."
                )
            other = self.get_segment_beyond_bend(element, previous)
            if other and self.is_graded(other):
                joint = self.add_bend(element, previous, other)
                self.follow(other, element, joint, drop)
            else:
                self.move_and_continue(element, previous, drop)
            return

        axis = self.get_axis(element)
        is_reversed = self.is_connected_at_end(element, previous)
        if is_vertical(axis):
            # Vertical segments absorb the difference in length, so nothing beyond them moves.
            if is_moved:
                near = axis[1 if is_reversed else 0] + Vector((0, 0, drop))
                far = axis[0 if is_reversed else 1]
                length = (far - near).dot((axis[0] - axis[1] if is_reversed else axis[1] - axis[0]).normalized())
                if length < MIN_LENGTH:
                    raise SlopeError(f"{element.is_a()}/{element.Name} is too short to absorb {abs(drop):.3f} m.")
                self.plan.axes[element] = (far, near) if is_reversed else (near, far)
            return
        if self.is_graded(element):
            self.tilt(element, joint, drop, is_reversed)
            return
        self.move_and_continue(element, previous, drop)

    def is_graded(self, segment: ifcopenshell.entity_instance) -> bool:
        """Whether a segment beyond the free end gets the slope too."""
        axis = self.get_axis(segment)
        return self.scope == "RUN" and abs(axis[1].z - axis[0].z) < get_run(axis) * MAX_RUN_SLOPE

    def move_and_continue(
        self, element: ifcopenshell.entity_instance, previous: ifcopenshell.entity_instance, drop: float
    ) -> None:
        if abs(drop) > TOLERANCE:
            self.plan.drops[element] = drop
        elif self.scope == "SEGMENT":
            return
        for port in tool.System.get_ports(element):
            neighbour = self.get_neighbour(port)
            if neighbour and neighbour != previous:
                self.follow(neighbour, element, tool.System.get_port_world_position(port), drop)

    def visit(self, element: ifcopenshell.entity_instance) -> None:
        if element in self.visited:
            raise SlopeError("The segment is part of a closed loop, which cannot keep a slope.")
        self.visited.add(element)

    def get_segment_beyond_bend(
        self, fitting: ifcopenshell.entity_instance, segment: ifcopenshell.entity_instance
    ) -> Union[ifcopenshell.entity_instance, None]:
        """The segment that a bend connects to ``segment``, if the bend can be recreated at another angle.

        Other fittings keep their shape, and are only moved along with the port they are connected to."""
        if not segment.is_a("IfcFlowSegment") or not _is_bend_fitting(fitting):
            return None
        others = [e for e in tool.System.neighbours_at_ports(fitting) if e != segment]
        if len(others) != 1 or not others[0].is_a("IfcFlowSegment"):
            return None
        if not self.get_bend_data(fitting):
            return None
        profile = tool.Model.get_flow_segment_profile(segment)
        if not profile or not profile.is_a("IfcCircleProfileDef"):
            # Bends that turn sideways between sloped segments are only supported for round profiles.
            directions = [(axis[1] - axis[0]).to_2d() for axis in (self.get_axis(segment), self.get_axis(others[0]))]
            if abs(directions[0].cross(directions[1])) > TOLERANCE:
                return None
        return others[0]

    def get_bend_data(self, fitting: ifcopenshell.entity_instance) -> Union[dict, None]:
        fitting_type_obj = tool.Ifc.get_object(ifcopenshell.util.element.get_type(fitting))
        pset_data = tool.Model.get_modeling_bbim_pset_data(fitting_type_obj, "BBIM_Fitting")
        return pset_data["data_dict"] if pset_data else None

    def add_bend(
        self,
        fitting: ifcopenshell.entity_instance,
        segment: ifcopenshell.entity_instance,
        other: ifcopenshell.entity_instance,
    ) -> Vector:
        """Plan to recreate a bend and return the point where the axes of its segments meet."""
        axes = (self.get_axis(segment), self.get_axis(other))
        joint = tool.Cad.intersect_edges(*axes)[0]
        ends = [tool.Cad.closest_and_furthest_vectors(joint, axis) for axis in axes]
        angle = pi - (ends[0][1] - ends[0][0]).angle(ends[1][1] - ends[1][0])

        data = self.get_bend_data(fitting)
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        radius = data["radius"] * unit_scale
        arc = (radius + data["main_profile_dimension"] * unit_scale) * tan(angle / 2)
        lengths = [max((near - joint).length - arc, 0.0) for near, _ in ends]
        self.plan.bends[fitting] = Bend(fitting, [segment, other], lengths, radius)
        return joint

    def get_joint(
        self,
        segment: ifcopenshell.entity_instance,
        neighbour: ifcopenshell.entity_instance,
        port: ifcopenshell.entity_instance,
    ) -> Vector:
        """Point where two directly connected segments meet.

        The ports of mitred segments are at the end of their uncut bodies, so they cannot be used."""
        axis, other_axis = self.get_axis(segment), self.get_axis(neighbour)
        angle = (axis[1] - axis[0]).angle(other_axis[1] - other_axis[0])
        if min(angle, pi - angle) < radians(MIN_MITRE_ANGLE):
            return tool.System.get_port_world_position(port)
        return tool.Cad.intersect_edges(axis, other_axis)[0]

    def get_axis(self, segment: ifcopenshell.entity_instance) -> Axis:
        obj = tool.Ifc.get_object(segment)
        if not obj:
            raise SlopeError(f"{segment.is_a()}/{segment.Name} is not loaded.")
        return tool.Model.get_flow_segment_axis(obj)

    def get_segment_port(
        self, segment: ifcopenshell.entity_instance, at_start: bool
    ) -> Union[ifcopenshell.entity_instance, None]:
        return MEPGenerator.get_segment_data(segment).get("start_port" if at_start else "end_port")

    def get_neighbour(
        self, port: Union[ifcopenshell.entity_instance, None]
    ) -> Union[ifcopenshell.entity_instance, None]:
        if port and (connected_port := tool.System.get_connected_port(port)):
            return tool.System.get_port_relating_element(connected_port)

    def is_connected_at_end(
        self, segment: ifcopenshell.entity_instance, previous: ifcopenshell.entity_instance
    ) -> bool:
        return self.get_neighbour(self.get_segment_port(segment, at_start=False)) == previous


def apply_slope_plan(plan: SlopePlan) -> None:
    affected = set(plan.axes) | set(plan.drops)
    for element in affected:
        tool.Model.sync_object_ifc_position(tool.Ifc.get_object(element))

    for element, axis in plan.axes.items():
        obj = tool.Ifc.get_object(element)
        old_axis = tool.Model.get_flow_segment_axis(obj)
        rotation = (old_axis[1] - old_axis[0]).rotation_difference(axis[1] - axis[0])
        # A tilt happens in the vertical plane of the segment, so profiles that were level stay level.
        obj.matrix_world = Matrix.LocRotScale(axis[0], rotation @ obj.matrix_world.to_quaternion(), None)
    for element, drop in plan.drops.items():
        tool.Ifc.get_object(element).location.z += drop
    bpy.context.view_layer.update()
    for element in plan.drops:
        tool.Model.sync_object_ifc_position(tool.Ifc.get_object(element))

    for element, axis in plan.axes.items():
        DumbProfileJoiner().recreate_profile(element, tool.Ifc.get_object(element), list(axis), list(axis))

    # Mitres are cut in both segments, including the ones that did not tilt themselves.
    for element in get_path_neighbours(plan.axes) - set(plan.axes):
        DumbProfileJoiner().recreate_profile(element, tool.Ifc.get_object(element))

    for bend in plan.bends.values():
        recreate_bend(bend)


def get_path_neighbours(elements: dict[ifcopenshell.entity_instance, Axis]) -> set[ifcopenshell.entity_instance]:
    neighbours = set()
    for element in elements:
        neighbours.update(rel.RelatedElement for rel in element.ConnectedTo)
        neighbours.update(rel.RelatingElement for rel in element.ConnectedFrom)
    return neighbours


def recreate_bend(bend: Bend) -> None:
    ifc_file = tool.Ifc.get()
    systems = ifcopenshell.util.system.get_element_systems(bend.fitting)
    start_segment, end_segment = bend.segments
    bpy.ops.bim.mep_add_bend(
        start_segment_id=start_segment.id(),
        end_segment_id=end_segment.id(),
        start_length=bend.lengths[0],
        end_length=bend.lengths[1],
        radius=bend.radius,
        editing_bend_id=bend.fitting.id(),
    )
    fitting = tool.System.find_bridging_fitting(start_segment, end_segment)
    for system in systems:
        ifcopenshell.api.system.assign_system(ifc_file, products=[fitting], system=system)


def get_active_segment(context: bpy.types.Context) -> Union[ifcopenshell.entity_instance, None]:
    obj = context.active_object
    if obj and (element := tool.Ifc.get_entity(obj)) and tool.System.has_editable_slope(element):
        return element


class EditMEPSlope(bpy.types.Operator, tool.Ifc.Operator):
    bl_idname = "bim.edit_mep_slope"
    bl_label = "Edit Slope"
    bl_description = "Change the slope of the active pipe or duct segment and move what is connected to it along"
    bl_options = {"REGISTER", "UNDO"}

    slope: bpy.props.FloatProperty(
        name="Slope (%)",
        description="Rise per horizontal distance from the start to the end of the segment. Negative falls to the end",
        precision=2,
    )
    anchor: bpy.props.EnumProperty(
        name="Anchor",
        description="The end of the segment that keeps its elevation",
        items=(
            ("START", "Start", "Keep the start of the segment and move its end"),
            ("END", "End", "Keep the end of the segment and move its start"),
        ),
        default="START",
    )
    scope: bpy.props.EnumProperty(
        name="Apply To",
        items=(
            ("SEGMENT", "This Segment", "Connected elements beyond the free end are raised or lowered as they are"),
            ("RUN", "Run", "Segments beyond the free end get the same slope, up to the next vertical segment"),
        ),
        default="SEGMENT",
    )

    if TYPE_CHECKING:
        slope: float
        anchor: Literal["START", "END"]
        scope: Literal["SEGMENT", "RUN"]

    @classmethod
    def poll(cls, context):
        if not tool.Ifc.get() or not get_active_segment(context):
            cls.poll_message_set("The active object must be a parametric pipe or duct segment.")
            return False
        return True

    def invoke(self, context, event):
        slope = tool.System.get_segment_slope(context.active_object)
        if slope is None:
            self.report({"ERROR"}, "A vertical segment has no slope to edit.")
            return {"CANCELLED"}
        self.slope = slope * 100
        return context.window_manager.invoke_props_dialog(self)

    def _execute(self, context):
        obj = context.active_object
        selected_objects = context.selected_objects[:]
        context.view_layer.update()
        try:
            plan = SlopePlanner(get_active_segment(context), self.slope / 100, self.anchor, self.scope).create_plan()
        except SlopeError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        apply_slope_plan(plan)
        # Recreating bends changes the selection.
        tool.Blender.set_objects_selection(
            context, obj, [o for o in selected_objects if tool.Blender.is_valid_data_block(o)]
        )
        return {"FINISHED"}
