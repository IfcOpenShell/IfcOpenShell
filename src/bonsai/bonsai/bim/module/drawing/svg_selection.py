# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""Outline what is selected, on top of a drawing's SVG too, which covers the outline that Blender draws itself."""

from functools import cache
from typing import Any

import bmesh
import bpy
import gpu
import numpy as np
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader

import bonsai.tool as tool
from bonsai.bim.module.drawing import svg_text
from bonsai.bim.module.drawing.data import DecoratorData, DrawingsData
from bonsai.bim.module.drawing.svg_gpu_linework import TO_FRAMEBUFFER

MAX_WIDTH = 12
# In pixels, around an annotation. Without it, small text would drown in its own outline.
ANNOTATION_GAP = 3


@cache
def get_mask_shader() -> gpu.types.GPUShader:
    info = gpu.types.GPUShaderCreateInfo()
    info.vertex_in(0, "VEC3", "pos")
    info.push_constant("MAT4", "toClip")
    info.push_constant("FLOAT", "number")
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("void main() { gl_Position = toClip * vec4(pos, 1.0); }")
    info.fragment_source("void main() { fragColor = vec4(number, 0.0, 0.0, 1.0); }")
    return gpu.shader.create_from_info(info)


@cache
def get_outline_shader() -> gpu.types.GPUShader:
    info = gpu.types.GPUShaderCreateInfo()
    info.vertex_in(0, "VEC2", "pos")
    info.push_constant("VEC4", "color")
    info.push_constant("VEC2", "corner")
    info.push_constant("FLOAT", "width")
    info.push_constant("BOOL", "srgbTarget")  # Blender sets this itself.
    info.sampler(0, "FLOAT_2D", "mask")
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
    info.fragment_source(
        TO_FRAMEBUFFER
        + """
void main() {
  ivec2 at = ivec2(gl_FragCoord.xy) - ivec2(corner), limit = textureSize(mask, 0) - 1;
  float own = texelFetch(mask, clamp(at, ivec2(0), limit), 0).r, alpha = 0.0;
  int reach = int(ceil(width));
  for (int y = -reach; y <= reach; y++) {
    for (int x = -reach; x <= reach; x++) {
      // Between two selected objects, only one of them has the line.
      if (texelFetch(mask, clamp(at + ivec2(x, y), ivec2(0), limit), 0).r > own) {
        alpha = max(alpha, clamp(width + 0.5 - length(vec2(x, y)), 0.0, 1.0));
      }
    }
  }
  if (alpha == 0.0) { discard; }
  fragColor = toFramebuffer(vec4(color.rgb, color.a * alpha));
}
"""
    )
    return gpu.shader.create_from_info(info)


def get_distance_info() -> gpu.types.GPUShaderCreateInfo:
    info = gpu.types.GPUShaderCreateInfo()
    info.vertex_in(0, "VEC2", "pos")
    info.push_constant("VEC2", "corner")
    info.push_constant("FLOAT", "gap")
    info.push_constant("FLOAT", "width")
    info.sampler(0, "FLOAT_2D", "source")
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
    return info


@cache
def get_row_distance_shader() -> gpu.types.GPUShader:
    """How far away the nearest drawn pixel of the same row is. Rows first and columns next is a lot
    less to look at than everything around a pixel."""
    info = get_distance_info()
    info.fragment_source(
        """
void main() {
  ivec2 at = ivec2(gl_FragCoord.xy) - ivec2(corner);
  int last = textureSize(source, 0).x - 1, reach = int(ceil(gap + width)) + 1;
  float nearest = 1000.0;
  for (int x = -reach; x <= reach; x++) {
    if (at.x + x >= 0 && at.x + x <= last && texelFetch(source, at + ivec2(x, 0), 0).a > 0.3) {
      nearest = min(nearest, abs(float(x)));
    }
  }
  fragColor = vec4(nearest, 0.0, 0.0, 1.0);
}
"""
    )
    return gpu.shader.create_from_info(info)


@cache
def get_ring_shader() -> gpu.types.GPUShader:
    info = get_distance_info()
    info.push_constant("VEC4", "color")
    info.push_constant("BOOL", "srgbTarget")  # Blender sets this itself.
    info.fragment_source(
        TO_FRAMEBUFFER
        + """
void main() {
  ivec2 at = ivec2(gl_FragCoord.xy) - ivec2(corner), limit = textureSize(source, 0) - 1;
  int reach = int(ceil(gap + width)) + 1;
  float nearest = 1000.0;
  for (int y = -reach; y <= reach; y++) {
    if (at.y + y >= 0 && at.y + y <= limit.y) {
      nearest = min(nearest, length(vec2(texelFetch(source, ivec2(clamp(at.x, 0, limit.x), at.y + y), 0).r, y)));
    }
  }
  float alpha = clamp(nearest - gap + 0.5, 0.0, 1.0) * clamp(gap + width + 0.5 - nearest, 0.0, 1.0);
  if (alpha == 0.0) { discard; }
  fragColor = toFramebuffer(vec4(color.rgb, color.a * alpha));
}
"""
    )
    return gpu.shader.create_from_info(info)


@persistent
def note_changes(scene, depsgraph):
    for update in depsgraph.updates:
        if update.is_updated_geometry and isinstance(update.id, bpy.types.Object):
            SelectionOutline.batches.pop(update.id.name, None)


@persistent
def note_replacement(*args):
    SelectionOutline.clear()


class SelectionOutline:
    installed = None
    installed_annotations = None
    handler = None  # Of decorations, which knows how to draw annotations.
    # Kept until the shape of an object changes, by its name.
    batches: dict[str, Any] = {}
    target = None
    annotation_target = None

    @staticmethod
    def get_handlers():
        handlers = bpy.app.handlers
        return (
            (handlers.depsgraph_update_post, note_changes),
            (handlers.undo_post, note_replacement),
            (handlers.redo_post, note_replacement),
            (handlers.load_post, note_replacement),
        )

    @classmethod
    def install(cls) -> None:
        cls.uninstall()
        if bpy.app.background:
            return
        cls.installed = bpy.types.SpaceView3D.draw_handler_add(cls.draw, (), "WINDOW", "POST_VIEW")
        # Decorations are drawn in pixels.
        cls.installed_annotations = bpy.types.SpaceView3D.draw_handler_add(
            cls.draw_annotations, (), "WINDOW", "POST_PIXEL"
        )
        for handlers, handler in cls.get_handlers():
            handlers.append(handler)

    @classmethod
    def uninstall(cls) -> None:
        if cls.installed is not None:
            bpy.types.SpaceView3D.draw_handler_remove(cls.installed, "WINDOW")
            cls.installed = None
        if cls.installed_annotations is not None:
            bpy.types.SpaceView3D.draw_handler_remove(cls.installed_annotations, "WINDOW")
            cls.installed_annotations = None
        for handlers, handler in cls.get_handlers():
            if handler in handlers:
                handlers.remove(handler)
        cls.clear()

    @classmethod
    def clear(cls) -> None:
        cls.batches, cls.target, cls.annotation_target, cls.handler = {}, None, None, None

    @classmethod
    def get_batch(cls, obj: bpy.types.Object):
        if obj.name not in cls.batches:
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            batch = None
            if mesh := evaluated.to_mesh():
                positions = np.empty(len(mesh.vertices) * 3, np.float32)
                mesh.vertices.foreach_get("co", positions)
                # Lines for a curve, or a mesh that is only edges.
                kind, items, name = "TRIS", mesh.loop_triangles, "vertices"
                if not len(mesh.polygons):
                    kind, items = "LINES", mesh.edges
                else:
                    mesh.calc_loop_triangles()
                if len(items):
                    indices = np.empty(len(items) * (3 if kind == "TRIS" else 2), np.int32)
                    items.foreach_get(name, indices)
                    indices = indices.reshape(len(items), -1)
                    batch = batch_for_shader(
                        get_mask_shader(), kind, {"pos": positions.reshape(-1, 3)}, indices=indices
                    )
                evaluated.to_mesh_clear()
            cls.batches[obj.name] = batch
        return cls.batches[obj.name]

    @classmethod
    def get_objects(cls, context: bpy.types.Context) -> list[bpy.types.Object]:
        annotations = {obj.name for obj, _ in cls.get_annotations(context)}
        result = []
        for obj in context.selected_objects:
            if obj.type not in ("MESH", "CURVE", "SURFACE", "FONT") or obj.mode == "EDIT":
                continue
            if obj.name not in annotations:  # Those have an outline of their own.
                result.append(obj)
        return result

    @classmethod
    def get_annotations(cls, context: bpy.types.Context) -> list[tuple[bpy.types.Object, Any]]:
        """Get the selected annotations that are visible as they are in a drawing, and what draws each of them."""
        from bonsai.bim.module.drawing import decoration

        props = tool.Drawing.get_document_props()
        if (
            context.region_data.view_perspective != "CAMERA"
            or context.scene.camera is None
            or not (props.should_draw_decorations or props.should_draw_svg_overlay)
        ):
            return []
        selected = {
            obj.name
            for obj in context.selected_objects
            if obj.mode != "EDIT" and (element := tool.Ifc.get_entity(obj)) and element.is_a("IfcAnnotation")
        }
        if not selected:
            return []
        if not DrawingsData.is_loaded:
            DrawingsData.load()
        if not DecoratorData.is_loaded:
            cls.handler = cls.handler or decoration.DecorationsHandler()
            DecoratorData.load(cls.handler)
        try:
            return [(obj, by) for obj, by in DecoratorData.data["object_decorators"] if obj.name in selected]
        except ReferenceError:
            DecoratorData.is_loaded = False
            return []

    @classmethod
    def draw(cls) -> None:
        context = bpy.context
        preferences = tool.Blender.get_addon_preferences()
        width = preferences.selection_outline_width
        if width <= 0 or not context.region_data:
            return
        has_svg = (
            context.region_data.view_perspective == "CAMERA" and context.scene.DocProperties.should_draw_svg_overlay
        )
        if not has_svg and not context.space_data.overlay.show_overlays:
            return
        color = tuple(preferences.decorator_color_selected)
        blend, test, mask = gpu.state.blend_get(), gpu.state.depth_test_get(), gpu.state.depth_mask_get()
        try:
            gpu.state.depth_test_set("NONE")
            gpu.state.depth_mask_set(False)
            batches = [(obj, batch) for obj in cls.get_objects(context) if (batch := cls.get_batch(obj))]
            if batches:
                cls.draw_outline(context, batches, color, width * context.preferences.system.ui_scale)
            if has_svg and context.mode == "EDIT_MESH":  # Otherwise Blender's own is visible.
                gpu.state.blend_set("ALPHA")
                cls.draw_edited_mesh(context, color, width)
        finally:
            gpu.state.blend_set(blend)
            gpu.state.depth_test_set(test)
            gpu.state.depth_mask_set(mask)

    @classmethod
    def draw_annotations(cls) -> None:
        context = bpy.context
        preferences = tool.Blender.get_addon_preferences()
        width = preferences.selection_outline_width
        if width <= 0 or not context.region_data or not (annotations := cls.get_annotations(context)):
            return
        size = (context.region.width, context.region.height)
        if cls.annotation_target is None or cls.annotation_target[0] != size:
            drawn, rows = gpu.types.GPUTexture(size, format="RGBA8"), gpu.types.GPUTexture(size, format="R32F")
            framebuffers = [gpu.types.GPUFrameBuffer(color_slots=texture) for texture in (drawn, rows)]
            cls.annotation_target = size, drawn, rows, *framebuffers
        _, drawn, rows, drawn_framebuffer, rows_framebuffer = cls.annotation_target
        scale = context.preferences.system.ui_scale
        blend = gpu.state.blend_get()
        try:
            with drawn_framebuffer.bind():
                drawn_framebuffer.clear(color=(0, 0, 0, 0))
                for obj, decorator in annotations:
                    decorator.text_style = svg_text.get_text_style(obj)
                    decorator.should_place_characters = context.scene.DocProperties.should_draw_svg_overlay
                    decorator.decorate(context, obj)
            gpu.state.blend_set("NONE")
            with rows_framebuffer.bind():
                cls.draw_distance(get_row_distance_shader(), drawn, (0, 0), width, scale)
            gpu.state.blend_set("ALPHA")
            shader = get_ring_shader()
            shader.bind()
            shader.uniform_float("color", tuple(preferences.decorator_color_selected))
            cls.draw_distance(shader, rows, gpu.state.viewport_get()[:2], width, scale)
        finally:
            gpu.state.blend_set(blend)

    @staticmethod
    def draw_distance(shader, source, corner, width, scale):
        shader.bind()
        shader.uniform_float("corner", corner)
        shader.uniform_float("gap", ANNOTATION_GAP * scale)
        shader.uniform_float("width", min(width * scale, MAX_WIDTH))
        shader.uniform_sampler("source", source)
        batch_for_shader(shader, "TRI_FAN", {"pos": ((-1, -1), (1, -1), (1, 1), (-1, 1))}).draw(shader)

    @classmethod
    def draw_outline(cls, context, batches, color, width):
        size = (context.region.width, context.region.height)
        if cls.target is None or cls.target[0] != size:
            texture = gpu.types.GPUTexture(size, format="R32F")
            cls.target = size, texture, gpu.types.GPUFrameBuffer(color_slots=texture)
        _, texture, framebuffer = cls.target
        perspective = context.region_data.perspective_matrix
        with framebuffer.bind():
            framebuffer.clear(color=(0, 0, 0, 0))
            gpu.state.blend_set("NONE")
            shader = get_mask_shader()
            shader.bind()
            for number, (obj, batch) in enumerate(batches, 1):
                shader.uniform_float("toClip", perspective @ obj.matrix_world)
                shader.uniform_float("number", number)
                batch.draw(shader)
        gpu.state.blend_set("ALPHA")
        shader = get_outline_shader()
        shader.bind()
        shader.uniform_float("color", color)
        shader.uniform_float("corner", gpu.state.viewport_get()[:2])
        shader.uniform_float("width", min(width, MAX_WIDTH))
        shader.uniform_sampler("mask", texture)
        batch_for_shader(shader, "TRI_FAN", {"pos": ((-1, -1), (1, -1), (1, 1), (-1, 1))}).draw(shader)

    @classmethod
    def draw_edited_mesh(cls, context, color, width):
        lines = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        points = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
        for obj in context.objects_in_mode:
            if obj.type != "MESH":
                continue
            mesh = bmesh.from_edit_mesh(obj.data)
            edges = [e for e in mesh.edges if not e.hide]
            chosen = [v.co for e in edges if e.select for v in e.verts]
            vertices = [v.co for v in mesh.verts if v.select and not v.hide]
            with gpu.matrix.push_pop():
                gpu.matrix.multiply_matrix(obj.matrix_world)
                lines.bind()
                lines.uniform_float("viewportSize", (context.region.width, context.region.height))
                everything = [v.co for e in edges for v in e.verts]
                for positions, line_color, line_width in ((everything, (0, 0, 0, 1), 1.5), (chosen, color, width)):
                    if positions:
                        lines.uniform_float("lineWidth", line_width)
                        lines.uniform_float("color", line_color)
                        batch_for_shader(lines, "LINES", {"pos": positions}).draw(lines)
                if vertices:
                    gpu.state.point_size_set(width + 4)
                    points.bind()
                    points.uniform_float("color", color)
                    batch_for_shader(points, "POINTS", {"pos": vertices}).draw(points)
