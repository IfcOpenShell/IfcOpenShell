# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""PROTOTYPE. Approximates a drawing's linework on the graphics card, so it can follow an object being moved.

The camera of a drawing doesn't move, so everything that depends on shape is prepared once. Moving an
element only changes its matrix, which is a small texture. Hidden lines are found by comparing each
line to an image of how far away the nearest surface is.
"""

import html
import json
import re
import subprocess
import tempfile
import time
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple, Optional
from xml.etree import ElementTree

import bmesh
import bpy
import gpu
import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.unit
import numpy as np
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector

import bonsai.tool as tool
from bonsai.bim.module.drawing import svg_browser

WIDTH = 8192  # Of the textures that hold data.
OBJECT_TEXELS = 7
EDGE_TEXELS = 4
SILHOUETTE, ALWAYS, CREASE, CUT = 0, 1, 2, 3
CREASE_COS = 0.99998

COMMON = """
vec4 cell(sampler2D t, int i) { return texelFetch(t, ivec2(i % 8192, i / 8192), 0); }
vec3 place(int o, vec3 p) {
  vec4 q = vec4(p, 1.0);
  return vec3(dot(cell(objects, o * 7), q), dot(cell(objects, o * 7 + 1), q), dot(cell(objects, o * 7 + 2), q));
}
"""

DEPTH_VERT = """
void main() {
  int o = int(pos.w);
  vec3 p = place(o, pos.xyz);
  vec4 flags = cell(objects, o * 7 + 4);
  float shown = isCap > 0.5 ? flags.y : isCap < -0.5 ? flags.x - flags.z : flags.x;
  depth = isCap > 0.5 ? 0.0 : -p.z;
  joined = isCap > 0.5 ? joinGroup : 0.0;
  fill = isCap > 0.5 ? color : cell(objects, o * 7 + 5);
  paper = vec2(page.x + p.x * page.z, page.y - p.y * page.z);
  gl_Position = shown > 0.5 ? toClip * vec4(p.xy, 0.0, 1.0) : vec4(2.0, 2.0, 2.0, 1.0);
  if (shown > 0.5) { gl_Position.z = clamp(depth / far, 0.0, 1.0) * 2.0 - 1.0; }
}
"""
DEPTH_FRAG = """
void main() {
  if (depth < 0.0 || depth > far) { discard; }
  fragColor = vec4(depth, joined, 0.0, 1.0);
}
"""
FILL_FRAG = """
vec4 hatch(int i, vec2 at) {
  vec4 place = texelFetch(hatches, ivec2(0, i), 0), m = texelFetch(hatches, ivec2(1, i), 0);
  vec4 n = texelFetch(hatches, ivec2(2, i), 0);
  vec2 q = fract(vec2(m.x * at.x + m.z * at.y + n.x, m.y * at.x + m.w * at.y + n.y) / n.zw);
  return texelFetch(tiles, ivec2(place.xy + min(q * place.zw, place.zw - 1.0)), 0);
}
void main() {
  if (fill.a < 0.01) { discard; }
  if (depth < 0.0 || depth > texelFetch(surfaces, ivec2(gl_FragCoord.xy) - ivec2(corner), 0).r + 0.0005) { discard; }
  if (fill.a > 1.5) {
    vec2 dx = dFdx(paper) / 4.0, dy = dFdy(paper) / 4.0;
    vec4 sum = vec4(0.0);
    for (int x = 0; x < 4; x++) {
      for (int y = 0; y < 4; y++) { sum += hatch(int(fill.r), paper + dx * (float(x) - 1.5) + dy * (float(y) - 1.5)); }
    }
    fragColor = toFramebuffer(vec4(sum.rgb / 16.0, 1.0));
    return;
  }
  fragColor = toFramebuffer(fill);
}
"""

LINE_VERT = """
void main() {
  int i = (gl_VertexID / 6) * 4 + int(unused);
  int corner = gl_VertexID % 6;
  vec4 a = cell(edges, i), b = cell(edges, i + 1), c = cell(edges, i + 2), d = cell(edges, i + 3);
  int o = int(a.w), kind = int(b.w);
  vec4 flags = cell(objects, o * 7 + 4);
  vec4 look = kind >= 3 ? c : cell(objects, o * 7 + 3);
  vec3 p = place(o, a.xyz), q = place(o, b.xyz);
  bool shown = look.w > 0.0 && (kind >= 3 ? flags.y : flags.x) > 0.5;
  if (kind >= 3) {
    p.z = q.z = 0.0;
  } else {
    if (kind != 1) {
      vec3 zs = cell(objects, o * 7 + 2).xyz;
      bool f0 = dot(zs, c.xyz) > 1e-4, f1 = dot(zs, d.xyz) > 1e-4;
      shown = shown && (f0 != f1 || (kind == 2 && f0));
    }
    // Only keep what is beyond the cut.
    float s = -p.z, t = -q.z;
    if (s < 1e-4 && t < 1e-4) { shown = false; }
    else if (s < 0.0) { p = mix(p, q, s / (s - t)); }
    else if (t < 0.0) { q = mix(q, p, t / (t - s)); }
  }
  vec2 m = (toClip * vec4(p.xy, 0.0, 1.0)).xy * size * 0.5, n = (toClip * vec4(q.xy, 0.0, 1.0)).xy * size * 0.5;
  // Dashes of edges in the same place have to match.
  if (m.x > n.x + 0.01 || (abs(m.x - n.x) <= 0.01 && m.y > n.y)) {
    vec2 w = m; m = n; n = w;
    vec3 v = p; p = q; q = v;
  }
  float len = length(n - m);
  if (len < 0.01 || !shown) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  vec2 u = (n - m) / len, v = vec2(-u.y, u.x);
  halfWidth = max(look.w * pixelsPerMm, 0.7) * 0.5;
  float r = halfWidth + 1.0;
  bool atEnd = corner == 1 || corner == 2 || corner == 4;
  bool up = corner == 2 || corner == 4 || corner == 5;
  along = atEnd ? len + r : -r;
  across = up ? r : -r;
  total = len;
  depths = vec2(-p.z, -q.z);
  ends = vec4(m, n) + size.xyxy * 0.5;
  tint = look.rgb;
  dash = (kind >= 3 ? d : cell(objects, o * 7 + 6)) * pixelsPerMm;
  tested = kind >= 3 ? float(3 - kind) : 1.0;
  gl_Position = vec4((m + u * along + v * across) / (size * 0.5), 0.0, 1.0);
}
"""
LINE_FRAG = """
void main() {
  float t = clamp(along / total, 0.0, 1.0);
  float distance = length(vec2(along - t * total, across));
  float alpha = clamp(halfWidth + 0.5 - distance, 0.0, 1.0);
  if (alpha <= 0.0) { discard; }
  float period = dash.x + dash.y + dash.z + dash.w;
  if (period > 2.0) {
    float at = mod(t * total, period);
    if (at > dash.x && (at < dash.x + dash.y || at > dash.x + dash.y + dash.z)) { discard; }
  }
  if (tested < 0.5) {
    // Elements that are joined have no line where they touch.
    vec2 u = normalize(ends.zw - ends.xy) * 1.5, c = mix(ends.xy, ends.zw, t);
    ivec2 limit = textureSize(surfaces, 0) - 1;
    float a = texelFetch(surfaces, clamp(ivec2(floor(c + vec2(-u.y, u.x))), ivec2(0), limit), 0).g;
    float b = texelFetch(surfaces, clamp(ivec2(floor(c - vec2(-u.y, u.x))), ivec2(0), limit), 0).g;
    if (tested < -0.5 && a == -tested && b == -tested) { discard; }
  }
  if (tested > 0.5) {
    ivec2 at = ivec2(floor(mix(ends.xy, ends.zw, t)));
    float depth = mix(depths.x, depths.y, t);
    ivec2 limit = textureSize(surfaces, 0) - 1;
    float farthest = 0.0;
    for (int x = -1; x <= 1; x++) {
      for (int y = -1; y <= 1; y++) {
        farthest = max(farthest, texelFetch(surfaces, clamp(at + ivec2(x, y), ivec2(0), limit), 0).r);
      }
    }
    if (depth > farthest + 0.0015 || depth > far) { discard; }
  }
  fragColor = toFramebuffer(vec4(tint, alpha));
}
"""


TO_FRAMEBUFFER = (
    "vec4 toFramebuffer(vec4 c) { if (!srgbTarget) { return c; } vec3 low = c.rgb / 12.92, "
    "high = pow((c.rgb + 0.055) / 1.055, vec3(2.4)); "
    "return vec4(mix(low, high, step(0.04045, c.rgb)), c.a); }\n"
)


@cache
def get_ink_shader() -> gpu.types.GPUShader:
    """Draws an image without its white paper."""
    info = gpu.types.GPUShaderCreateInfo()
    interface = gpu.types.GPUStageInterfaceInfo("bonsai_ink")
    interface.smooth("VEC2", "uv")
    info.vertex_in(0, "VEC3", "pos")
    info.vertex_in(1, "VEC2", "texCoord")
    info.vertex_out(interface)
    info.push_constant("MAT4", "toClip")
    info.push_constant("BOOL", "srgbTarget")  # Blender sets this itself.
    info.sampler(0, "FLOAT_2D", "image")
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("void main() { uv = texCoord; gl_Position = toClip * vec4(pos, 1.0); }")
    info.fragment_source(
        TO_FRAMEBUFFER
        + "void main() { vec3 c = toFramebuffer(texture(image, uv)).rgb; float a = 1.0 - min(c.r, min(c.g, c.b)); "
        "if (a < 0.004) { discard; } fragColor = vec4((c - (1.0 - a)) / a, a); }"
    )
    return gpu.shader.create_from_info(info)


@cache
def get_paper_shader() -> gpu.types.GPUShader:
    """Draws the page where the scene is empty, and removes what Blender drew on top of the scene."""
    info = gpu.types.GPUShaderCreateInfo()
    info.vertex_in(0, "VEC2", "pos")
    info.push_constant("MAT4", "toClip")
    info.push_constant("VEC2", "corner")
    info.push_constant("FLOAT", "far")
    info.push_constant("FLOAT", "isEverywhere")
    info.sampler(0, "FLOAT_2D", "surfaces")
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("void main() { gl_Position = toClip * vec4(pos, -far * 0.9999, 1.0); }")
    info.fragment_source(
        "void main() { float depth = texelFetch(surfaces, ivec2(gl_FragCoord.xy) - ivec2(corner), 0).r; "
        "fragColor = isEverywhere > 0.5 || depth > far ? vec4(1.0) : vec4(0.0); }"
    )
    return gpu.shader.create_from_info(info)


def get_other_triangles(to_camera: Matrix) -> list[np.ndarray]:
    """Get anything else with a surface, in the camera's coordinates: linked models, and meshes without IFC."""
    result, meshes = [], {}
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        obj = instance.object
        if obj.type != "MESH" or obj.display_type not in ("SOLID", "TEXTURED") or not obj.data.polygons:
            continue
        if not instance.is_instance and (tool.Ifc.get_entity(obj.original) or not obj.original.visible_get()):
            continue
        if obj.data.name_full not in meshes:
            meshes[obj.data.name_full] = read_mesh(obj.data)[0]
        corners = meshes[obj.data.name_full].reshape(-1, 3)
        matrix = np.array(to_camera @ instance.matrix_world)
        result.append((corners @ matrix[:3, :3].T + matrix[:3, 3]).astype(np.float32))
    return result


def has_no_surface(obj: bpy.types.Object) -> bool:
    """Whether Blender draws no surface for an object, such as a virtual element, which is only a wireframe."""
    if obj.display_type not in ("SOLID", "TEXTURED") or not obj.visible_get():
        return True

    def get_alpha(material):
        for node in material.node_tree.nodes if material.node_tree else ():
            if node.type == "BSDF_PRINCIPLED" and not node.inputs["Alpha"].is_linked:
                return node.inputs["Alpha"].default_value
        return material.diffuse_color[3]

    materials = [slot.material for slot in obj.material_slots if slot.material]
    return bool(materials) and all(get_alpha(material) < 0.01 for material in materials)


class Style(NamedTuple):
    fill: tuple[float, float, float, float]
    stroke: tuple[float, float, float, float]  # The last is the width in mm. No stroke is 0.
    dash: tuple[float, float, float, float] = (0, 0, 0, 0)


STYLE_SCRIPT = """
const out = [];
for (const g of document.querySelectorAll("g.bonsai-probe")) {
  const s = getComputedStyle(g.querySelector("path")), t = getComputedStyle(g);
  const isHidden = s.display == "none" || t.display == "none" || s.visibility != "visible" || +s.opacity * +t.opacity == 0;
  if (isHidden) { out.push(["none", "1", "none", "0", "1", "none"]); continue; }
  out.push([s.fill, s.fillOpacity, s.stroke, s.strokeWidth, s.strokeOpacity, s.strokeDasharray]);
}
const hatches = {};
for (const p of document.querySelectorAll("pattern")) {
  const t = p.patternTransform.baseVal.consolidate(), m = (t ? t.matrix : p.ownerSVGElement.createSVGMatrix()).inverse();
  hatches[p.id] = [m.a, m.b, m.c, m.d, m.e, m.f, p.width.baseVal.value, p.height.baseVal.value];
}
document.body.innerHTML = "<pre id=out></pre>";
document.getElementById("out").textContent = JSON.stringify([out, hatches]);
"""


def get_definitions(source: str) -> str:
    """Get the stylesheet and the hatches of a drawing."""
    svg = "{http://www.w3.org/2000/svg}"
    ElementTree.register_namespace("", svg[1:-1])
    ElementTree.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    children = ElementTree.fromstring(source.encode())
    return "".join(
        ElementTree.tostring(c, encoding="unicode") for c in children if c.tag in (svg + "defs", svg + "style")
    )


def render_hatches(definitions: str, hatches: list[list[float]], names: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Get an image with one tile of each hatch, and for each where it is and how it repeats."""
    x = y = height = 0
    table, cells = np.zeros((len(names), 3, 4), np.float32), []
    for i, (name, (*matrix, w, h)) in enumerate(zip(names, hatches)):
        scale = min(16, 1000 / max(w, h))
        size = max(1, round(w * scale)), max(1, round(h * scale))
        if x + size[0] > 2048:
            x, y, height = 0, y + height + 2, 0
        cells.append(
            f'<g transform="translate({x},{y}) scale({size[0] / w},{size[1] / h})">'
            f'<rect width="{w}" height="{h}" style="stroke:none;fill:url(\'#{html.escape(name)}\')"/></g>'
        )
        table[i] = (x, y, *size), matrix[:4], (*matrix[4:], w, h)
        x, height = x + size[0] + 2, max(height, size[1])
    size = (2048, y + height)
    # Repeating a tile takes care of its transformation.
    definitions = re.sub(r'(<pattern\b[^>]*?)\spatternTransform="[^"]*"', r"\1", definitions)
    page = svg_browser.Page(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size[0]} {size[1]}">{definitions}{"".join(cells)}</svg>',
        Path(tempfile.gettempdir()),
    )
    browser = svg_browser.Browser(svg_browser.find_browser())
    try:
        pixels = browser.render(page, page.view_box, size).pixels
    finally:
        browser.close()
    return np.ascontiguousarray(pixels.reshape(size[1], size[0], 4)[::-1]), table


def compute_styles(definitions: str, section: str, classes: list[str]) -> tuple[list[Style], dict]:
    """Let the browser work out what the drawing's stylesheet means for each combination of classes."""
    probes = "".join(
        f'<g class="{html.escape(c)}"><g class="bonsai-probe {html.escape(c)}"><path d="M0,0L1,1"/></g></g>'
        for c in classes
    )
    probes = re.sub(r'<g class="[^"]*">(<g class="bonsai-probe)', r"<g>\1", probes)
    with tempfile.TemporaryDirectory(prefix="bonsai_gpu_", ignore_cleanup_errors=True) as folder:
        page = Path(folder) / "page.html"
        page.write_text(
            f'<!DOCTYPE html><meta charset=utf-8><body><svg xmlns="http://www.w3.org/2000/svg">{definitions}'
            f'<g class="{html.escape(section)}">{probes}</g></svg><script>{STYLE_SCRIPT}</script>',
            "utf-8",
        )
        result = subprocess.run(
            [
                svg_browser.find_browser(),
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--disable-extensions",
                "--host-resolver-rules=MAP * ~NOTFOUND",
                f"--user-data-dir={Path(folder) / 'profile'}",
                "--dump-dom",
                page.as_uri(),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    text = result.stdout.decode("utf-8", "replace")
    rows, hatches = json.loads(html.unescape(re.search(r'<pre id="out">(.*?)</pre>', text, re.S)[1]))

    def color(value, opacity):
        if match := re.match(r"rgba?\(([^)]*)\)", value):
            values = [float(v) for v in re.split(r"[\s,/]+", match[1].strip())]
            return (*(v / 255 for v in values[:3]), (values[3] if len(values) > 3 else 1.0) * float(opacity))
        if match := re.match(r"""url\(["']?#([^"')]*)""", value):
            if match[1] not in hatches:
                return (0.0, 0.0, 0.0, 0.0)
            return (float(used.setdefault(match[1], len(used))), 0.0, 0.0, 2.0)  # See the shader.
        return (0.0, 0.0, 0.0, 0.0)

    styles, used = [], {}
    for fill, fill_opacity, stroke, width, stroke_opacity, dash in rows:
        r, g, b, a = color(stroke, stroke_opacity)
        dashes = [float(v) for v in re.findall(r"[\d.]+", dash)]
        dashes = tuple((dashes * 2 if len(dashes) % 2 else dashes)[:4]) + (0.0,) * 4
        width = float(width.replace("px", "")) if a else 0.0
        styles.append(Style(color(fill, fill_opacity), (r, g, b, width), dashes[:4]))
    return styles, {name: hatches[name] for name in used}


def affects_linework(file: ifcopenshell.file, edits: list) -> bool:
    """Whether IFC edits may have changed linework, as opposed to annotations or nothing at all."""
    for transaction in edits:
        classes = set()
        for operation in transaction.operations:
            if "value" in operation:
                classes.add(operation["value"]["type"])
            elif "id" in operation:
                try:
                    classes.add(file.by_id(operation["id"]).is_a())
                except RuntimeError:
                    classes.add("")  # It was removed later on.
        # Saving a project updates its documents, and only annotations have text.
        ignored = ("IfcDocument", "IfcTextLiteral")
        if "IfcAnnotation" not in classes and any(not c.startswith(ignored) for c in classes):
            return True
    return False


class Styles:
    """How to draw each element and material layer, and which of them are joined when cut."""

    JOIN_CRITERIA = "class,cut_material.Name,/Pset_.*Common/.Status,EPset_Status.Status,EPset_Status.UserDefinedStatus"

    def __init__(self, drawing, objects, camera, source: str):
        from bonsai.bim.module.drawing.operator import CreateDrawing

        pset = ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing") or {}
        helper = SimpleNamespace(
            metadata=tool.Drawing.get_drawing_metadata(drawing),
            MATERIAL_QUERY_HEADS=CreateDrawing.MATERIAL_QUERY_HEADS,
            CUT_MATERIAL_QUERY_HEAD=CreateDrawing.CUT_MATERIAL_QUERY_HEAD,
            get_cut_material=lambda element, layer: CreateDrawing.get_cut_material(None, element, layer),
        )
        criteria = [q.strip() for q in (pset.get("JoinCriteria") or self.JOIN_CRITERIA).split(",") if q.strip()]
        join_classes = [c.strip() for c in (pset.get("JoinClasses") or "IfcWall,IfcSlab").split(",") if c.strip()]
        classes, wanted = {}, {}
        self.groups = {}
        self.has_surfaces = tool.Drawing.get_camera_props(camera).fill_mode != "NONE"
        joined = {}  # Classes of everything in a group, as the exact linework makes one shape of it.
        for obj in objects:
            element = tool.Ifc.get_entity(obj)
            to_camera = camera.matrix_world.inverted() @ obj.matrix_world
            heights = [(to_camera @ Vector(corner)).z for corner in obj.bound_box]
            layers = [None]
            material = ifcopenshell.util.element.get_material(element, should_skip_usage=True)
            if material and material.is_a("IfcMaterialLayerSet"):
                layers += material.MaterialLayers
            for layer in layers:
                names = " ".join(CreateDrawing.get_svg_classes(helper, element, layer))
                key = (element.id(), layer and layer.id())
                for kind in ("cut", "projection", "surface") if layer is None else ("cut",):
                    wanted[(*key, kind)] = classes.setdefault(f"{names} {kind}", len(classes))
                if any(element.is_a(c) for c in join_classes):
                    self.groups[key] = tuple(map(str, CreateDrawing.get_join_keys(helper, element, layer, criteria)))
                    if min(heights) < 0 < max(heights):
                        joined.setdefault(self.groups[key], {}).update(dict.fromkeys(names.split()))
        for key, group in self.groups.items():
            if group in joined:
                names = " ".join(joined[group])
                wanted[(*key, "joined")] = classes.setdefault(f"{names} cut", len(classes))
        definitions = get_definitions(source)
        section = re.search(r'<g [^>]*class="(section[^"]*)"', source)
        styles, hatches = compute_styles(definitions, section[1] if section else "", list(classes))
        self.tiles, self.hatches = np.ones((1, 1, 4), np.float32), np.ones((1, 3, 4), np.float32)
        if hatches:
            self.tiles, self.hatches = render_hatches(definitions, list(hatches.values()), list(hatches))
        self.styles = {key: styles[i] for key, i in wanted.items()}


def find_smooth_edges(edges, directions, dots, pairs) -> np.ndarray:
    """Find edges that only exist because a curved surface was split into flat strips.

    A shallow edge is one of those if a face has another next to it, in the same direction. Unlike a
    limit to the angle alone, this keeps the edges of shallow slopes, such as those to a floor drain.
    """
    is_smooth = np.zeros(len(dots), bool)
    low = np.flatnonzero(pairs.any(axis=1) & (dots > 0.9) & (dots < 0.99999))
    if not len(low):
        return is_smooth
    # Triangles in the same plane count as one face.
    labels = np.arange(edges.max() + 1)
    flat = pairs[pairs.any(axis=1) & (dots >= 0.99999)]
    for _ in range(20):
        lowest = np.minimum(labels[flat[:, 0]], labels[flat[:, 1]])
        previous = labels.copy()
        np.minimum.at(labels, flat[:, 0], lowest)
        np.minimum.at(labels, flat[:, 1], lowest)
        if (labels == previous).all():
            break
    faces, members = labels[pairs[low]].T.ravel(), np.tile(low, 2)
    order = np.argsort(faces, kind="stable")
    faces, members = faces[order], members[order]
    for step in (1, 2, 3):  # Enough for a face of a few sides.
        same = faces[step:] == faces[:-step]
        a, b = members[step:][same], members[:-step][same]
        parallel = np.abs((directions[a] * directions[b]).sum(axis=1)) > 0.97
        is_smooth[a[parallel & (a != b)]] = is_smooth[b[parallel & (a != b)]] = True
    return is_smooth


def read_mesh(mesh: bpy.types.Mesh) -> tuple[np.ndarray, np.ndarray, bool]:
    """Get the corners of its triangles, its edges that may be visible from somewhere, and if it is closed."""
    co = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    edges = np.empty(len(mesh.edges) * 2, np.int32)
    mesh.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    if not mesh.polygons:
        return np.empty((0, 3), np.float32), pack_edges(co[edges], np.full(len(edges), ALWAYS)), False
    triangles = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    normals = np.empty(len(mesh.polygons) * 3, np.float32)
    mesh.polygons.foreach_get("normal", normals)
    normals = normals.reshape(-1, 3)
    totals = np.empty(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("loop_total", totals)
    loop_edges = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("edge_index", loop_edges)

    # Edges with the same ends are the same edge, even if the mesh has separate vertices for each face.
    unique = np.unique(np.round(co * 1e5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    ends = np.sort(unique[edges], axis=1).astype(np.int64)
    first, same = np.unique(ends[:, 0] * len(co) + ends[:, 1], return_index=True, return_inverse=True)[1:]
    same = same.reshape(-1)[loop_edges]
    faces = np.repeat(np.arange(len(totals)), totals)
    order = np.argsort(same, kind="stable")
    counts = np.bincount(same, minlength=len(first))
    starts = np.concatenate(([0], np.cumsum(counts)[:-1]))
    faces = faces[order]
    n0, n1 = np.zeros((len(first), 3), np.float32), np.zeros((len(first), 3), np.float32)
    pairs = counts == 2
    n0[pairs], n1[pairs] = normals[faces[starts[pairs]]], normals[faces[starts[pairs] + 1]]
    dots = (n0 * n1).sum(axis=1)
    face_pairs = np.zeros((len(first), 2), np.int64)
    face_pairs[pairs] = np.column_stack((faces[starts[pairs]], faces[starts[pairs] + 1]))
    directions = co[edges[first, 1]] - co[edges[first, 0]]
    directions /= np.maximum(np.linalg.norm(directions, axis=1), 1e-9)[:, None]
    is_smooth = find_smooth_edges(faces, directions, np.where(pairs, dots, 0), face_pairs)
    kinds = np.where(pairs, np.where((dots < CREASE_COS) & ~is_smooth, CREASE, SILHOUETTE), ALWAYS)
    keep = (ends[first, 0] != ends[first, 1]) & ~(pairs & (dots > 0.9999995))
    # Faces of an open mesh may point either way, and are seen from both sides.
    if (counts == 1).any():
        kinds[kinds == CREASE] = ALWAYS
    return (
        co[triangles],
        pack_edges(co[edges[first[keep]]], kinds[keep], n0[keep], n1[keep]),
        bool((counts[ends[first, 0] != ends[first, 1]] == 2).all()),
    )


def pack_edges(ends, kinds, n0=None, n1=None) -> np.ndarray:
    result = np.zeros((len(ends), EDGE_TEXELS, 4), np.float32)
    if len(ends):
        result[:, 0, :3], result[:, 1, :3], result[:, 1, 3] = ends[:, 0], ends[:, 1], kinds
    if n0 is not None:
        result[:, 2, :3], result[:, 3, :3] = n0, n1
    return result


class Layers:
    """Where the material layers of an element are, in its own coordinates."""

    def __init__(self, element, obj):
        self.planes: list[tuple[int, Vector, Vector]] = []
        self.normal = Vector((0, 0, 1))
        material = ifcopenshell.util.element.get_material(element)
        if not material or material.is_a() not in ("IfcMaterialLayerSet", "IfcMaterialLayerSetUsage"):
            return
        unit_scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
        no = tool.Drawing.get_extrusion_vector(element).normalized()
        co, direction = Vector(), "AXIS3"
        layer_set, sense = material, 1
        if material.is_a("IfcMaterialLayerSetUsage"):
            layer_set, direction = material.ForLayerSet, material.LayerSetDirection
            offset = material.OffsetFromReferenceLine * unit_scale
            co = Vector((0, offset, 0)) if direction == "AXIS2" else Vector((0, 0, offset))
            no = (
                no.cross(Vector((1, 0, 0)))
                if direction == "AXIS2"
                else Vector((direction == "AXIS1", 0, direction == "AXIS3"))
            )
            sense = 1 if material.DirectionSense == "POSITIVE" else -1
        no = no * sense
        layers = list(layer_set.MaterialLayers)
        middle = sum((Vector(v) for v in obj.bound_box), Vector()) / 8
        if (middle - co).dot(no) < 0:
            no, layers = -no, layers[::-1]
        self.normal = no
        for layer in layers:
            start = co.copy()
            co = co + no * layer.LayerThickness * unit_scale
            self.planes.append((layer.id(), start, co.copy()))


def cut_mesh(
    mesh, plane_co, plane_no, layers: Layers, is_closed: bool
) -> list[tuple[Optional[int], np.ndarray, np.ndarray]]:
    """Get the triangles and outlines of a cut, for each layer if there are any."""

    def read(bm):
        lines = [[v.co[:] for v in e.verts] for e in bm.edges]
        triangles = [[l.vert.co[:] for l in loops] for loops in bm.calc_loop_triangles()]
        return np.array(triangles, np.float32).reshape(-1, 3, 3), np.array(lines, np.float32).reshape(-1, 2, 3)

    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(
            bm, geom=geom, dist=0.0001, plane_co=plane_co, plane_no=plane_no, clear_outer=True, clear_inner=True
        )
        if not bm.edges:
            return []
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.000001)
        outline = read(bm)[1]
        if not is_closed and not layers.planes:  # The exact linework doesn't fill these either.
            return [(None, np.empty((0, 3, 3), np.float32), outline)]
        bmesh.ops.triangle_fill(bm, use_dissolve=True, edges=bm.edges)
        if not layers.planes:
            return [(None, read(bm)[0], outline)]
        result = []
        last = len(layers.planes) - 1
        for i, (layer, start, end) in enumerate(layers.planes):
            part = bm.copy()
            for co, keep_before in ((end, True), (start, False)):
                if i != (last if keep_before else 0):
                    geom = part.verts[:] + part.edges[:] + part.faces[:]
                    bmesh.ops.bisect_plane(
                        part,
                        geom=geom,
                        dist=0.0001,
                        plane_co=co,
                        plane_no=layers.normal,
                        clear_outer=keep_before,
                        clear_inner=not keep_before,
                    )
            result.append((layer, *read(part)))
            part.free()
        return result
    finally:
        bm.free()


def make_texture(data: np.ndarray) -> gpu.types.GPUTexture:
    data = data.reshape(-1, 4)
    rows = max(1, -(-len(data) // WIDTH))
    full = np.zeros((rows * WIDTH, 4), np.float32)
    full[: len(data)] = data
    buffer = gpu.types.Buffer("FLOAT", full.size, full.ravel())
    return gpu.types.GPUTexture((WIDTH, rows), format="RGBA32F", data=buffer)


def make_image(data: np.ndarray) -> gpu.types.GPUTexture:
    buffer = gpu.types.Buffer("FLOAT", data.size, np.ascontiguousarray(data, np.float32).ravel())
    return gpu.types.GPUTexture((data.shape[1], data.shape[0]), format="RGBA32F", data=buffer)


class Shapes:
    """Triangles and edges on the graphics card."""

    def __init__(self, triangles: np.ndarray, edges: np.ndarray, colors: Optional[np.ndarray] = None, group: int = 0):
        self.count = len(edges)
        self.edges = make_texture(edges) if len(edges) else None
        if self.edges:  # Blender 5.2 needs a buffer, though the shader reads everything from the texture.
            layout = gpu.types.GPUVertFormat()
            layout.attr_add(id="unused", comp_type="F32", len=1, fetch_mode="FLOAT")
            buffer = gpu.types.GPUVertBuf(layout, len(edges) * 6)
            buffer.attr_fill("unused", np.zeros((len(edges) * 6, 1), np.float32))
            self.lines = gpu.types.GPUBatch(type="TRIS", buf=buffer)
        self.batch = None
        if len(triangles):
            layout = gpu.types.GPUVertFormat()
            layout.attr_add(id="pos", comp_type="F32", len=4, fetch_mode="FLOAT")
            layout.attr_add(id="color", comp_type="F32", len=4, fetch_mode="FLOAT")
            layout.attr_add(id="joinGroup", comp_type="F32", len=1, fetch_mode="FLOAT")
            buffer = gpu.types.GPUVertBuf(layout, len(triangles))
            buffer.attr_fill("joinGroup", np.full((len(triangles), 1), group, np.float32))
            buffer.attr_fill("pos", triangles)
            buffer.attr_fill("color", np.zeros((len(triangles), 4), np.float32) if colors is None else colors)
            self.batch = gpu.types.GPUBatch(type="TRIS", buf=buffer)


def get_objects(elements) -> list[bpy.types.Object]:
    """Get what a drawing shows, even if it's hidden in the viewport, as that makes no difference to a drawing."""
    return [
        obj
        for element in sorted(elements, key=lambda e: e.id())
        if element.is_a("IfcElement")
        and not element.is_a("IfcFeatureElement")
        and isinstance(obj := tool.Ifc.get_object(element), bpy.types.Object)
        and obj.type == "MESH"
    ]


class Linework:
    shaders = None

    def __init__(
        self,
        camera: bpy.types.Object,
        objects: list[bpy.types.Object],
        styles: Styles,
        scale: float,
        paper: tuple[float, float],
    ):
        started = time.perf_counter()
        self.camera, self.styles, self.scale = camera, styles, scale
        self.objects = objects
        self.page = (paper[0] / 2, paper[1] / 2, 1000 * scale)
        self.tiles, self.hatches = make_image(styles.tiles), make_image(styles.hatches)
        self.elements = [tool.Ifc.get_entity(obj) for obj in objects]
        self.visible = [obj.visible_get() for obj in objects]
        self.indices = {obj.name: i for i, obj in enumerate(objects)}
        self.data = np.zeros((len(objects) + 1, OBJECT_TEXELS, 4), np.float32)
        self.data[-1, :3], self.data[-1, 4, 0] = np.eye(4)[:3], 1  # Anything that isn't one of these objects.
        self.layers: dict[int, Layers] = {}
        self.cuts: dict[int, tuple] = {}
        self.closed: list[bool] = []
        self.numbers: dict = {}  # Of each group of joined elements.
        self.known: dict[int, Matrix] = {}
        self.moved: set[int] = set()
        self.targets: dict = {}
        self.moved_cuts, self.moved_cuts_key = None, None
        self.to_camera = camera.matrix_world.inverted()
        meshes, triangles, edges = {}, [], []
        for i, obj in enumerate(objects):
            if obj.data.name not in meshes:
                meshes[obj.data.name] = read_mesh(obj.data)
            tris, lines, closed = meshes[obj.data.name]
            self.closed.append(closed)
            tris, lines = np.column_stack((tris.reshape(-1, 3), np.full(tris.size // 3, i, np.float32))), lines.copy()
            lines[:, 0, 3] = i
            triangles.append(tris)
            edges.append(lines)
            style = styles.styles[(self.elements[i].id(), None, "projection")]
            self.data[i, 3], self.data[i, 6] = style.stroke, style.dash
            self.data[i, 5] = styles.styles[(self.elements[i].id(), None, "surface")].fill
            self.data[i, 4, :2] = 1
            self.data[i, 4, 2] = has_no_surface(obj)
            self.place(i)
        for corners in get_other_triangles(self.to_camera):
            triangles.append(np.column_stack((corners, np.full(len(corners), len(objects), np.float32))))
        read = time.perf_counter()
        for i in range(len(objects)):
            self.update_cut(i)
        self.static_cuts = {i: cut[0] for i, cut in self.cuts.items()}
        cut = time.perf_counter()
        self.solids = Shapes(np.concatenate(triangles), np.concatenate(edges))
        self.caps = self.make_cuts(range(len(objects)))
        self.texture = make_texture(self.data)
        done = time.perf_counter()
        self.report = {
            "objects": len(objects),
            "triangles": sum(map(len, triangles)) // 3,
            "edges": self.solids.count,
            "cut": sum(1 for c in self.cuts.values() if c[1]),
            "read": round(read - started, 2),
            "cutting": round(cut - read, 2),
            "upload": round(done - cut, 2),
        }

    def place(self, i: int) -> None:
        matrix = self.objects[i].matrix_world
        self.known[i] = matrix.copy()
        self.data[i, :3] = np.array(self.to_camera @ matrix, np.float32)[:3]

    def update_cut(self, i: int) -> None:
        obj = self.objects[i]
        if not obj.data.polygons:
            return
        plane = obj.matrix_world.inverted_safe() @ self.camera.matrix_world
        normal = plane.col[2].xyz.normalized()
        distance = normal.dot(plane.translation)
        # Sliding along the plane doesn't change the cut.
        key = tuple(round(v, 5) for v in (*normal, distance))
        if i in self.cuts and self.cuts[i][0] == key:
            return
        sides = [normal.dot(Vector(corner)) - distance for corner in obj.bound_box]
        parts = []
        if min(sides) < -1e-4 and max(sides) > 1e-4:
            if i not in self.layers:
                self.layers[i] = Layers(self.elements[i], obj)
            parts = cut_mesh(obj.data, plane.translation, normal, self.layers[i], self.closed[i])
        self.cuts[i] = (key, parts)

    def make_cuts(self, indices) -> list[Shapes]:
        """Get what to draw in order, with everything that is joined together in one."""
        groups = {}
        for i in indices:
            parts = self.cuts.get(i, (None, []))[1]
            for layer, tris, lines in parts:
                key = (self.elements[i].id(), layer)
                styles = self.styles.styles
                style = styles.get((*key, "joined")) or styles[(*key, "cut")]
                group = self.styles.groups.get(key)
                is_joined = group is not None and len(tris) > 0
                triangles, colors, edges = groups.setdefault((is_joined, group if is_joined else None), ([], [], []))
                tris = tris.reshape(-1, 3)
                triangles.append(np.column_stack((tris, np.full(len(tris), i, np.float32))))
                colors.append(np.tile(np.array(style.fill, np.float32), (len(tris), 1)))
                packed = pack_edges(lines, np.full(len(lines), CUT))
                packed[:, 0, 3], packed[:, 2], packed[:, 3] = i, style.stroke, style.dash
                edges.append(packed)
        groups = sorted(groups.items(), key=lambda g: (not g[0][0], str(g[0][1])))
        result = []
        for (is_joined, group), (triangles, colors, edges) in groups:
            number = self.numbers.setdefault(group, len(self.numbers) + 1) if is_joined else 0
            edges = np.concatenate(edges)
            edges[:, 1, 3] += number  # So that a line knows its own group.
            result.append(Shapes(np.concatenate(triangles), edges, np.concatenate(colors), number))
        return result

    def update(self) -> bool:
        """Follow objects that have moved."""
        changed = [i for i, obj in enumerate(self.objects) if obj.matrix_world != self.known[i]]
        visible = [obj.visible_get() for obj in self.objects]
        if visible != self.visible:
            self.visible = visible
            self.data[:-1, 4, 2] = [has_no_surface(obj) for obj in self.objects]
            self.texture = make_texture(self.data)
        for i in changed:
            self.place(i)
            self.update_cut(i)
            if self.cuts.get(i, (None,))[0] == self.static_cuts.get(i):
                self.moved.discard(i)
            else:
                self.moved.add(i)
            self.data[i, 4, 1] = i not in self.moved
        if changed:
            self.texture = make_texture(self.data)
            key = tuple((i, self.cuts[i][0]) for i in sorted(self.moved))
            if key != self.moved_cuts_key:
                self.moved_cuts_key = key
                self.moved_cuts = self.make_cuts(sorted(self.moved)) if key else None
                # Their flag hides the cut they had, so these belong to an object that is always shown.
        return bool(changed)

    @classmethod
    def get_shaders(cls):
        if cls.shaders:
            return cls.shaders

        def make(vert, frag, outputs, attributes, samplers, constants):
            info = gpu.types.GPUShaderCreateInfo()
            interface = gpu.types.GPUStageInterfaceInfo("bonsai_gpu_" + str(len(outputs)) + str(id(frag))[-5:])
            for kind, mode, name in outputs:
                getattr(interface, mode)(kind, name)
            for i, (kind, name) in enumerate(attributes):
                info.vertex_in(i, kind, name)
            for i, name in enumerate(samplers):
                info.sampler(i, "FLOAT_2D", name)
            for kind, name in constants:
                info.push_constant(kind, name)
            info.vertex_out(interface)
            info.fragment_out(0, "VEC4", "fragColor")
            info.vertex_source(COMMON + vert)
            info.push_constant("BOOL", "srgbTarget")  # Blender sets this itself.
            info.fragment_source(TO_FRAMEBUFFER + frag)
            return gpu.shader.create_from_info(info)

        attributes = (("VEC4", "pos"), ("VEC4", "color"), ("FLOAT", "joinGroup"))
        outputs = (
            ("FLOAT", "smooth", "depth"),
            ("VEC4", "flat", "fill"),
            ("VEC2", "smooth", "paper"),
            ("FLOAT", "flat", "joined"),
        )
        constants = (("MAT4", "toClip"), ("FLOAT", "far"), ("FLOAT", "isCap"), ("VEC3", "page"))
        depth = make(DEPTH_VERT, DEPTH_FRAG, outputs, attributes, ("objects",), constants)
        fill = make(
            DEPTH_VERT,
            FILL_FRAG,
            outputs,
            attributes,
            ("objects", "tiles", "hatches", "surfaces"),
            (*constants, ("VEC2", "corner")),
        )
        outputs = (
            ("FLOAT", "smooth", "along"),
            ("FLOAT", "smooth", "across"),
            ("FLOAT", "flat", "total"),
            ("FLOAT", "flat", "halfWidth"),
            ("FLOAT", "flat", "tested"),
            ("VEC2", "flat", "depths"),
            ("VEC4", "flat", "ends"),
            ("VEC4", "flat", "dash"),
            ("VEC3", "flat", "tint"),
        )
        constants = (("MAT4", "toClip"), ("VEC2", "size"), ("FLOAT", "far"), ("FLOAT", "pixelsPerMm"))
        line = make(LINE_VERT, LINE_FRAG, outputs, (("FLOAT", "unused"),), ("objects", "edges", "surfaces"), constants)
        cls.shaders = depth, fill, line
        return cls.shaders

    def draw(self, to_clip: Matrix, size: tuple[int, int], has_live_underlay: bool = False) -> None:
        """Into the active framebuffer. The matrix goes from the camera's own coordinates to the screen."""
        depth_shader, fill_shader, line_shader = self.get_shaders()
        far = self.camera.data.clip_end
        size = (int(size[0]), int(size[1]))
        if size not in self.targets:
            self.targets = {}
            surfaces = gpu.types.GPUTexture(size, format="RG32F")
            depth = gpu.types.GPUTexture(size, format="DEPTH_COMPONENT32F")
            framebuffer = gpu.types.GPUFrameBuffer(depth_slot=depth, color_slots=surfaces)
            paper_mask = gpu.types.GPUTexture(size, format="RG32F")
            paper_depth = gpu.types.GPUTexture(size, format="DEPTH_COMPONENT32F")
            paper_framebuffer = gpu.types.GPUFrameBuffer(depth_slot=paper_depth, color_slots=paper_mask)
            self.targets[size] = framebuffer, surfaces, depth, paper_framebuffer, paper_mask, paper_depth
        framebuffer, surfaces, _, paper_framebuffer, paper_mask, _ = self.targets[size]
        moved_texture = None
        if self.moved_cuts:
            data = self.data.copy()
            data[:, 4, 1] = 1
            moved_texture = make_texture(data)
        cuts = [(c, self.texture) for c in self.caps] + [(c, moved_texture) for c in self.moved_cuts or ()]

        def draw_triangles(shader, shapes, objects, is_cap):
            if shapes and shapes.batch:
                shader.bind()
                shader.uniform_sampler("objects", objects)
                shader.uniform_float("toClip", to_clip)
                shader.uniform_float("far", far)
                shader.uniform_float("isCap", is_cap)
                if shader is fill_shader:
                    shader.uniform_float("page", self.page)
                    shader.uniform_sampler("tiles", self.tiles)
                    shader.uniform_sampler("hatches", self.hatches)
                    shader.uniform_sampler("surfaces", surfaces)
                    shader.uniform_float("corner", corner)
                shapes.batch.draw(shader)

        def draw_lines(shapes, objects):
            if shapes and shapes.count:
                line_shader.bind()
                line_shader.uniform_sampler("objects", objects)
                line_shader.uniform_sampler("edges", shapes.edges)
                line_shader.uniform_sampler("surfaces", surfaces)
                line_shader.uniform_float("toClip", to_clip)
                line_shader.uniform_float("size", size)
                line_shader.uniform_float("far", far)
                line_shader.uniform_float("pixelsPerMm", pixels_per_mm)
                shapes.lines.draw(line_shader)

        pixels_per_mm = Vector((to_clip[0][0] * size[0], to_clip[1][0] * size[1])).length / 2 / (1000 * self.scale)
        blend, test, mask = gpu.state.blend_get(), gpu.state.depth_test_get(), gpu.state.depth_mask_get()
        with framebuffer.bind():
            framebuffer.clear(color=(1e9, 0, 0, 0), depth=1.0)
            gpu.state.blend_set("NONE")
            gpu.state.depth_test_set("LESS_EQUAL")
            gpu.state.depth_mask_set(True)
            draw_triangles(depth_shader, self.solids, self.texture, 0.0)
            for shapes, objects in cuts:
                draw_triangles(depth_shader, shapes, objects, 1.0)
        if has_live_underlay:
            with paper_framebuffer.bind():
                paper_framebuffer.clear(color=(1e9, 0, 0, 0), depth=1.0)
                draw_triangles(depth_shader, self.solids, self.texture, -1.0)
        gpu.state.depth_test_set("NONE")
        gpu.state.depth_mask_set(False)
        corner = gpu.state.viewport_get()[:2]
        if has_live_underlay:
            shader = get_paper_shader()
            x, y = self.page[0] / self.page[2], self.page[1] / self.page[2]
            batch = batch_for_shader(shader, "TRI_FAN", {"pos": ((-x, -y), (x, -y), (x, y), (-x, y))})
            gpu.state.blend_set("NONE")
            shader.bind()
            shader.uniform_float("toClip", to_clip)
            shader.uniform_float("corner", corner)
            shader.uniform_float("far", far)
            shader.uniform_sampler("surfaces", paper_mask)
            shader.uniform_float("isEverywhere", 0.0)
            batch.draw(shader)
            # Blender draws nothing for a surface that is fully transparent. Its depth can't be used alone, as
            # that includes the wires of annotations.
            gpu.state.depth_test_set("LESS_EQUAL")
            shader.uniform_float("isEverywhere", 1.0)
            batch.draw(shader)
            gpu.state.depth_test_set("NONE")
        gpu.state.blend_set("ALPHA")
        if self.styles.has_surfaces:
            draw_triangles(fill_shader, self.solids, self.texture, 0.0)
        draw_lines(self.solids, self.texture)
        for shapes, objects in cuts:
            draw_triangles(fill_shader, shapes, objects, 1.0)
            draw_lines(shapes, objects)
        gpu.state.blend_set(blend)
        gpu.state.depth_test_set(test)
        gpu.state.depth_mask_set(mask)
