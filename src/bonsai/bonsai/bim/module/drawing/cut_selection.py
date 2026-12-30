# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""Select an element by clicking on where a drawing cuts it. Nothing is there for Blender to select, as an element
is hollow, so it would pick whatever is visible through the cut instead."""

import time
from types import SimpleNamespace
from typing import Literal, Optional

import bpy
import numpy as np
from bpy_extras.view3d_utils import region_2d_to_origin_3d

import bonsai.tool as tool
from bonsai.bim.module.drawing.svg_gpu_linework import cut_mesh, has_no_surface

NO_LAYERS = SimpleNamespace(planes=[])
# The keymap of a tool and that of the viewport can both get the same press. No one clicks twice this fast.
SAME_PRESS = 0.05

last_press = (None, 0.0)


def get_area_at(triangles: np.ndarray, point: np.ndarray) -> Optional[float]:
    """Get the area of all 2D triangles, if the point is in any of them."""
    if not len(triangles):
        return None

    def cross(a, b):
        return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]

    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    sides = np.stack([cross(end - start, point - start) for start, end in ((a, b), (b, c), (c, a))])
    areas = np.abs(cross(b - a, c - a)) / 2
    is_inside = ((sides >= 0).all(0) | (sides <= 0).all(0)) & (areas > 0)
    return float(areas.sum()) if is_inside.any() else None


def can_be_cut(obj: bpy.types.Object, classes_no_cut: set[str]) -> bool:
    return (
        obj.type == "MESH"
        and not obj.hide_select
        and (element := tool.Ifc.get_entity(obj)) is not None
        and element.is_a("IfcElement")
        and not element.is_a("IfcFeatureElement")
        and element.is_a() not in classes_no_cut
        and not has_no_surface(obj)
    )


def find_cut_object(context: bpy.types.Context, position: tuple[int, int]) -> Optional[bpy.types.Object]:
    """Get what is cut at a position in a region, or the smallest if there's more than one."""
    camera, region_3d = context.scene.camera, context.region_data
    if (
        context.mode != "OBJECT"
        or not region_3d
        or region_3d.view_perspective != "CAMERA"
        or not camera
        or camera.data.type != "ORTHO"
        or not tool.Ifc.get()
        or not (drawing := tool.Ifc.get_entity(camera))
        or not drawing.is_a("IfcAnnotation")
    ):
        return
    to_camera = camera.matrix_world.normalized().inverted()
    point = np.array((to_camera @ region_2d_to_origin_3d(context.region, region_3d, position))[:2])
    classes_no_cut = {c.strip() for c in tool.Blender.get_addon_preferences().doc.classes_no_cut.split(",")}
    found, smallest = None, float("inf")
    for obj in context.visible_objects:
        if obj.type != "MESH":
            continue
        matrix = np.array(to_camera @ obj.matrix_world)
        corners = np.array(obj.bound_box) @ matrix[:3, :3].T + matrix[:3, 3]
        low, high = corners.min(0), corners.max(0)
        if low[2] > -1e-4 or high[2] < 1e-4 or (point < low[:2]).any() or (point > high[:2]).any():
            continue
        if not obj.data.polygons or not can_be_cut(obj, classes_no_cut):
            continue
        plane = obj.matrix_world.inverted_safe() @ camera.matrix_world
        for _, triangles, _ in cut_mesh(obj.data, plane.translation, plane.col[2].xyz.normalized(), NO_LAYERS, True):
            area = get_area_at((triangles @ matrix[:3, :3].T + matrix[:3, 3])[:, :, :2], point)
            if area is not None and area < smallest:
                found, smallest = obj, area
    return found


def select_cut_object(
    context: bpy.types.Context,
    position: tuple[int, int],
    previous: list[bpy.types.Object],
    mode: Literal["SET", "ADD", "SUB", "TOGGLE"] = "SET",
) -> bool:
    """Replace what Blender has just selected at a position by what is cut there.

    :param previous: What was selected before the click.
    """
    if not (obj := find_cut_object(context, position)):
        return False
    selected = context.selected_objects
    picked = set(previous) ^ set(selected) if mode != "SET" else set(selected)
    if not picked and mode != "SUB" and context.view_layer.objects.active:
        picked = {context.view_layer.objects.active}
    for other in picked:  # Annotations are drawn on top of what is cut.
        if (element := tool.Ifc.get_entity(other)) and element.is_a("IfcAnnotation"):
            return False
    result = set() if mode == "SET" else set(previous)
    is_selected = mode in ("SET", "ADD") or (mode == "TOGGLE" and obj not in result)
    result = result | {obj} if is_selected else result - {obj}
    for other in set(selected) - result:
        other.select_set(False)
    for other in result:
        other.select_set(True)
    if is_selected:
        context.view_layer.objects.active = obj
    return True


def click_cut_object(context: bpy.types.Context, position: tuple[int, int], toggle: bool) -> bool:
    """Select or toggle what is at a position, if anything is cut there."""
    global last_press
    if last_press[0] == position and time.monotonic() - last_press[1] < SAME_PRESS:
        return True
    if not find_cut_object(context, position):
        return False
    previous = context.selected_objects
    bpy.ops.view3d.select(toggle=toggle, deselect_all=not toggle, location=position)
    select_cut_object(context, position, previous, "TOGGLE" if toggle else "SET")
    last_press = (position, time.monotonic())
    return True


class SelectCut(bpy.types.Operator):
    bl_idname = "bim.select_cut"
    bl_label = "Select Cut Element"
    bl_description = "Select the element that a drawing cuts under the mouse"
    bl_options = {"INTERNAL", "UNDO"}

    toggle: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})
    # Bonsai's tools have nothing else to select with. Blender's own continue with theirs.
    should_select_others: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        position = (event.mouse_region_x, event.mouse_region_y)
        if not context.region or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        if not click_cut_object(context, position, self.toggle):
            if self.should_select_others:
                return bpy.ops.view3d.select("INVOKE_DEFAULT", toggle=self.toggle, deselect_all=not self.toggle)
            return {"PASS_THROUGH"}
        # The Tweak tool would toggle something else after this, and has no box to drag.
        if self.toggle and context.workspace.tools.from_space_view3d_mode("OBJECT").idname == "builtin.select":
            return {"FINISHED"}
        return {"FINISHED", "PASS_THROUGH"}  # So that it can still become a drag.
