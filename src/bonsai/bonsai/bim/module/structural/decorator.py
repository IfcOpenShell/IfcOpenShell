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
import weakref
from collections.abc import Iterable
from typing import Union

import blf
import bpy
import gpu
import numpy as np
from bpy.types import SpaceView3D
from bpy_extras.view3d_utils import location_3d_to_region_2d
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

import bonsai.tool as tool
from bonsai.bim.module.structural.load_decoration_data import (
    ScreenGrid,
    ShaderInfo,
    get_connection_eccentricities,
)


def update_loads_after_moves(scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph) -> None:
    """Redraw the shown loads and eccentricity arms when a structural item moves, so that they follow it"""
    if not tool.Ifc.get():
        return
    for update in depsgraph.updates:
        if update.is_updated_transform and isinstance(update.id, bpy.types.Object):
            element = tool.Ifc.get_entity(update.id.original)
            if element and element.is_a("IfcStructuralItem"):
                if LoadsDecorator.is_installed:
                    LoadsDecorator.update()
                if EccentricityDecorator.is_installed:
                    EccentricityDecorator.update()
                tool.Blender.update_all_viewports()
                return


def sync_eccentricity_decorator() -> None:
    """Install, update, or uninstall the eccentricity arm overlay based on the loaded IFC file"""
    ifc_file = tool.Ifc.get()
    has_ecc = bool(ifc_file and ifc_file.by_type("IfcRelConnectsWithEccentricity"))
    if has_ecc:
        if not EccentricityDecorator.is_installed:
            EccentricityDecorator.install(bpy.context)
        else:
            EccentricityDecorator.update()
    elif EccentricityDecorator.is_installed:
        EccentricityDecorator.uninstall()
    EccentricityDecorator.ifc_state = LoadsDecorator.get_ifc_state()
    tool.Blender.update_all_viewports()


class EccentricityDecorator(tool.Blender.ViewportDecorator):
    """Viewport decorator drawing rigid offset arms for IfcRelConnectsWithEccentricity independently of Show Loads"""

    draw_methods = (("draw", "POST_VIEW"),)
    arms: list[dict] = []
    ifc_state: tuple = ()
    line_width = 4.0
    color = (0.1, 0.85, 0.85, 1.0)

    @classmethod
    def install(cls, context: bpy.types.Context) -> None:
        if cls.is_installed:
            cls.uninstall()
        handler = cls()
        cls.handlers.append(SpaceView3D.draw_handler_add(handler.draw, (context,), "WINDOW", "POST_VIEW"))
        cls.update()
        cls.is_installed = True
        if update_loads_after_moves not in bpy.app.handlers.depsgraph_update_post:
            bpy.app.handlers.depsgraph_update_post.append(update_loads_after_moves)

    @classmethod
    def uninstall(cls) -> None:
        if not LoadsDecorator.is_installed and update_loads_after_moves in bpy.app.handlers.depsgraph_update_post:
            bpy.app.handlers.depsgraph_update_post.remove(update_loads_after_moves)
        super().uninstall()
        cls.arms = []
        cls.ifc_state = ()

    @classmethod
    def is_ifc_changed(cls) -> bool:
        """Whether the IFC may have changed since the eccentricity arms were last synced"""
        return cls.ifc_state != LoadsDecorator.get_ifc_state()

    @classmethod
    def update(cls) -> None:
        cls.arms = get_connection_eccentricities()
        cls.ifc_state = LoadsDecorator.get_ifc_state()

    def draw(self, context: bpy.types.Context) -> None:
        coords: list[tuple[float, float, float]] = []
        for arm in self.arms:
            if not LoadsDecorator.is_visible(arm):
                continue
            coords.append(tuple(float(v) for v in arm["start"]))
            coords.append(tuple(float(v) for v in arm["end"]))
        if not coords:
            return
        shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        shader.bind()
        region = context.region
        shader.uniform_float("viewportSize", (region.width, region.height))
        shader.uniform_float("lineWidth", self.line_width)
        shader.uniform_float("color", self.color)
        gpu.state.blend_set("ALPHA")
        gpu.state.depth_test_set("NONE")
        batch_for_shader(shader, "LINES", {"pos": coords}).draw(shader)
        gpu.state.depth_test_set("LESS_EQUAL")
        gpu.state.blend_set("NONE")


def show_loads(shown: bool) -> None:
    """Show or hide the structural loads overlay, and pick loads to edit while they are shown"""
    if shown and tool.Ifc.get():
        LoadsDecorator.install(bpy.context)
        if not bpy.app.timers.is_registered(start_load_picking):
            bpy.app.timers.register(start_load_picking)
    elif LoadsDecorator.is_installed:
        LoadsDecorator.uninstall()
    tool.Blender.update_all_viewports()


def show_loads_after_load() -> None:
    """Restore the loads overlay once a file and its IFC have loaded"""
    show_loads(tool.Structural.get_structural_props().show_loads)


def start_load_picking() -> None:
    """Start picking shown loads to edit, which needs a window to run an operator in"""
    if (
        LoadsDecorator.is_installed
        and not LoadsDecorator.is_picking
        and (windows := bpy.context.window_manager.windows)
    ):
        with bpy.context.temp_override(window=windows[0]):
            bpy.ops.bim.pick_structural_loads("INVOKE_DEFAULT")


class LoadsDecorator(tool.Blender.ViewportDecorator):
    """Decorator to show structural loads in 3D"""

    # draw_methods exists to satisfy ViewportDecorator.__init_subclass__'s
    # method-existence check; the override install below is what actually
    # registers handlers (the POST_VIEW binding passes no context arg, which
    # the base's generic install cannot express).
    draw_methods = (
        ("draw_load_values", "POST_PIXEL"),
        ("__call__", "POST_VIEW"),
    )
    decoration_data = None
    text_info = []
    shader_info = []
    depth_array = None
    pickables = []
    hovered: Union[dict, None] = None
    is_picking = False  # Whether bim.pick_structural_loads is running.
    ifc_state: tuple = ()  # The IFC the drawing data was made from, see get_ifc_state.

    @classmethod
    def install(cls, context: bpy.types.Context) -> None:
        if cls.is_installed:
            cls.uninstall()
        handler = cls()
        cls.handlers.append(
            SpaceView3D.draw_handler_add(handler.draw_load_values, ((context,)), "WINDOW", "POST_PIXEL")
        )
        cls.handlers.append(SpaceView3D.draw_handler_add(handler, (), "WINDOW", "POST_VIEW"))
        cls.decoration_data = ShaderInfo()
        cls.update()
        cls.is_installed = True
        if update_loads_after_moves not in bpy.app.handlers.depsgraph_update_post:
            bpy.app.handlers.depsgraph_update_post.append(update_loads_after_moves)
        cls.redraw_properties()

    @classmethod
    def uninstall(cls) -> None:
        if (
            not EccentricityDecorator.is_installed
            and update_loads_after_moves in bpy.app.handlers.depsgraph_update_post
        ):
            bpy.app.handlers.depsgraph_update_post.remove(update_loads_after_moves)
        super().uninstall()
        cls.pickables = []
        cls.hovered = None
        cls.ifc_state = ()
        cls.redraw_properties()

    @classmethod
    def redraw_properties(cls) -> None:
        """Redraw property editors, whose load case eyes show whether loads are shown"""
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "PROPERTIES":
                    area.tag_redraw()

    @staticmethod
    def get_ifc_state() -> tuple:
        """The file and its last transaction, which every IFC operator, undo and redo moves on

        The file is held by a weak reference: another file loaded where a freed one was has the same id(), and its
        last transaction is empty again, but a reference to a freed file equals no other.
        """
        from bonsai.bim.ifc import IfcStore

        ifc_file = tool.Ifc.get()
        return (weakref.ref(ifc_file) if ifc_file is not None else None, IfcStore.last_transaction)

    @classmethod
    def is_ifc_changed(cls) -> bool:
        """Whether the IFC may have changed since the drawing data was made"""
        return cls.ifc_state != cls.get_ifc_state()

    @classmethod
    def update(cls) -> None:
        cls.decoration_data.update()
        cls.ifc_state = cls.get_ifc_state()
        cls.text_info = cls.decoration_data.text_info
        cls.shader_info = cls.decoration_data.info
        cls.pickables = cls.decoration_data.pickables
        cls.hovered = None

    @classmethod
    def is_visible(cls, info: dict) -> bool:
        """Whether drawing data is shown: loads hide with their structural item, in the viewport being drawn"""
        if not (name := info.get("object")) or not (obj := bpy.data.objects.get(name)):
            return True
        space = bpy.context.space_data
        return obj.visible_get(viewport=space) if space and space.type == "VIEW_3D" else obj.visible_get()

    @classmethod
    def pick(cls, region: bpy.types.Region, rv3d: bpy.types.RegionView3D, x: float, y: float) -> Union[dict, None]:
        """Get the pickable load nearest the region coordinates x and y, if one is within a few pixels"""
        mouse = Vector((x, y))

        def get_distance(segments: Iterable, anywhere: bool = True) -> float:
            nearest = float("inf")
            for start, end in segments:
                tail = location_3d_to_region_2d(region, rv3d, Vector(start))
                tip = location_3d_to_region_2d(region, rv3d, Vector(end))
                if tail is None or tip is None or not (tip - tail).length:
                    continue
                along = max(0.0, min(1.0, (mouse - tail).dot(tip - tail) / (tip - tail).length_squared))
                if along * (tip - tail).length < 15 and not anywhere:
                    continue  # Leave the tail, where the loaded point is, free for selecting it.
                nearest = min(nearest, (tail + (tip - tail) * along - mouse).length)
            return nearest

        best, best_distance = None, 10.0
        for pickable in cls.pickables:
            if not cls.is_visible(cls.shader_info[pickable["info"]]):
                continue
            # An arrow is one segment; a drawing of several lines, as a line or area load's outline, is picked along
            # any of them.
            segments = pickable.get("segments") or [(pickable["tail"], pickable["tip"])]
            distance = get_distance(segments, pickable.get("anywhere", False))
            if distance >= best_distance:
                continue
            # A load drawn on or near its item's edges, as a small one is, leaves clicks there to the item.
            if (edges := pickable.get("edges")) and get_distance(edges) <= distance:
                continue
            best, best_distance = pickable, distance
        return best

    def __call__(self) -> None:
        """set gpu configurations to draw 3D representations"""
        if not self.shader_info:
            return  # No loads to draw.
        # set open gl configurations
        original_blend = gpu.state.blend_get()
        original_depth_test = gpu.state.depth_test_get()
        original_depth_mask = gpu.state.depth_mask_get()
        gpu.state.blend_set("ALPHA")
        gpu.state.depth_test_set("LESS_EQUAL")
        # Load glyphs stay behind the model but don't write depth, so they neither hide each other (later ones,
        # such as resultants, draw on top) nor hide the load values, whose visibility is tested against depth.
        gpu.state.depth_mask_set(False)

        self.draw_batch()

        # restore opengl configurations
        gpu.state.blend_set(original_blend)
        gpu.state.depth_test_set(original_depth_test)
        gpu.state.depth_mask_set(original_depth_mask)

    def draw_batch(self) -> None:
        """draw the 3D representation of loads"""
        if not self.decoration_data.is_empty:
            hovered = self.hovered["info"] if self.hovered else -1
            # Dashed lines first, as axes and construction are, so that arrows and solid lines cover them.
            order = sorted(range(len(self.shader_info)), key=lambda i: not self.shader_info[i].get("dashed"))
            for i in order:
                info = self.shader_info[i]
                if not self.is_visible(info):
                    continue
                shader = info["shader"]
                args = info["args"]
                indices = info["indices"]
                if not tool.Blender.validate_shader_batch_data(args["coord"], indices):
                    continue
                batch = batch_for_shader(shader, "TRIS", args, indices=indices)
                matrix = bpy.context.region_data.perspective_matrix
                shader.bind()
                shader.uniform_float("viewProjectionMatrix", matrix)

                for key, value in info["uniforms"]:
                    if key == "color" and i == hovered:
                        rgb = [min(c, 1.0) for c in value[:3]]
                        # Highlight by contrast: light arrows, such as white resultants, darken; others brighten.
                        if 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2] > 0.85:
                            value = tuple(c * 0.5 for c in rgb) + (1.0,)
                        else:
                            value = tuple(c + (1 - c) * 0.6 for c in rgb) + (1.0,)
                    shader.uniform_float(key, value)

                batch.draw(shader)

    def draw_load_values(self, context: bpy.types.Context) -> None:
        """draw text representing the load values"""
        if not self.text_info:
            return  # Nothing to draw, so spare reading the depth buffer.
        # getting depth buffer info, code adapted from:
        # https://blender.stackexchange.com/questions/177185/is-there-a-way-to-render-depth-buffer-into-a-texture-with-gpu-bgl-python-modules
        framebuffer = gpu.state.active_framebuffer_get()
        width = context.region.width
        height = context.region.height
        depth_buffer = framebuffer.read_depth(0, 0, width, height)
        depth_array = np.array(depth_buffer.to_list())

        f = context.area.spaces.active.clip_end
        n = context.area.spaces.active.clip_start

        self.depth_array = n / (f - (f - n) * depth_array) * (f - n)

        placed = self.get_screen_segments(context)
        font_size = 20.0 * tool.Structural.get_structural_props().label_size
        for info in self.text_info:
            if not self.is_visible(info):
                continue
            text_position = self.location_3d_to_region_2d(info["position"], context)
            if text_position is not None:
                font_id = 0
                blf.size(font_id, font_size)
                x, y = text_position[0], text_position[1]
                if (away := info.get("away")) is not None:
                    x, y = self.place_beside(info["position"], away, x, y, info["text"], context, placed)
                blf.position(font_id, x, y, text_position[2])
                # Labels take the colour of what they describe, lightened to stay legible on a dark viewport.
                r, g, b = (min(c, 1.0) + (1 - min(c, 1.0)) * 0.35 for c in info.get("color", (0.85, 0.85, 0.85))[:3])
                blf.color(font_id, r, g, b, 1.0)
                blf.draw(font_id, info["text"])

    def place_beside(
        self,
        position: Iterable,
        away: Iterable,
        x: float,
        y: float,
        text: str,
        context: bpy.types.Context,
        placed: Union[ScreenGrid, None] = None,
    ) -> tuple[float, float]:
        """Offset a label from its anchor towards away, so that it sits beside its line rather than on it.

        :param placed: The boxes of labels already drawn, and the arrows and lines on screen. The label moves
            until it clears them, or, if it cannot clear the lines within reach, to the nearest place clear of the
            other labels, and its box is added.
        """
        start = location_3d_to_region_2d(context.region, context.region_data, Vector(position))
        end = location_3d_to_region_2d(context.region, context.region_data, Vector(position) + Vector(away))
        if start is None or end is None or not (end - start).length:
            return x, y
        direction = (end - start).normalized()
        width, height = blf.dimensions(0, text)

        def get_box(towards: Vector, gap: float) -> tuple[float, float]:
            """The text box on the towards side of the anchor, centred across directions near perpendicular to it"""
            return (
                x + gap * towards.x + (0 if towards.x > 0.3 else -width if towards.x < -0.3 else -width / 2),
                y + gap * towards.y + (0 if towards.y > 0.3 else -height if towards.y < -0.3 else -height / 2),
            )

        if placed is None:
            return get_box(direction, 12)
        margin = 3
        # The nearest place clear of other labels and of lines, trying its own direction first at each distance,
        # then turning further from it, so that it moves round an arrow beside it rather than across it.
        turns = [math.radians(t) for t in (0, 30, -30, 60, -60, 90, -90, 135, -135, 180)]
        candidates = [
            Vector(
                (
                    direction.x * math.cos(t) - direction.y * math.sin(t),
                    direction.x * math.sin(t) + direction.y * math.cos(t),
                )
            )
            for t in turns
        ]
        # This runs on every redraw, so a label that finds no clear place within a number of tries keeps the nearest
        # one clear of the other labels.
        steps, tries = 60, 60
        chosen = fallback = None  # Clear of all; clear of the labels only, if lines cannot be cleared too.
        for step in range(steps):
            for towards in candidates:
                bx, by = get_box(towards, 12 + 4 * step)
                if placed.overlaps_box(bx, by, width, height, margin):
                    continue
                fallback = fallback or (bx, by)
                tries -= 1
                if tries < 0 or not placed.crosses_segment(
                    bx - margin, by - margin, width + 2 * margin, height + 2 * margin
                ):
                    chosen = (bx, by) if tries >= 0 else fallback
                    break
            if chosen:
                break
        x, y = chosen or fallback or get_box(direction, 12)
        placed.add_box(x, y, width, height)
        return x, y

    def get_screen_segments(self, context: bpy.types.Context) -> ScreenGrid:
        """The visible arrows and solid lines, as angle arcs, on screen, for labels to keep off"""
        segments = ScreenGrid()
        for info in self.shader_info:
            if not (ends := info.get("segment")) or not self.is_visible(info):
                continue
            points = [location_3d_to_region_2d(context.region, context.region_data, Vector(p)) for p in ends]
            if None not in points:
                segments.add_segment(*((p.x, p.y) for p in points))
        return segments

    def location_3d_to_region_2d(self, coord: Iterable, context: bpy.types.Context) -> Union[Vector, None]:
        """Convert from 3D space to 2D screen space.
        Filter out the text supposed to be hidden by 3D elements, using the depth array.
        It also hides text that are distant from the camera view to avoid clutter"""

        coord = Vector(coord)
        rv3d = context.region_data
        assert rv3d and context.region
        perspective = rv3d.view_perspective
        view_matrix = rv3d.view_matrix
        point_view_space = view_matrix @ coord

        if perspective == "ORTHO" or -10 < point_view_space.z < 0:
            prj = rv3d.perspective_matrix @ Vector((coord[0], coord[1], coord[2], 1.0))
            width_half = context.region.width / 2.0
            height_half = context.region.height / 2.0
            coord_2d = Vector(
                (
                    width_half + width_half * (prj.x / prj.w),
                    height_half + height_half * (prj.y / prj.w),
                    point_view_space.z,
                )
            )
            if (
                coord_2d[0] < 0
                or coord_2d[0] > context.region.width
                or coord_2d[1] > context.region.height
                or coord_2d[1] < 0
            ):
                return None
            depth = self.depth_array[int(coord_2d[1])][int(coord_2d[0])]
            if -0.98 * point_view_space.z > depth:
                return None
            return coord_2d
        return None
