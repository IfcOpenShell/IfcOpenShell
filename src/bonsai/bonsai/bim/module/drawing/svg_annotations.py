# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""Keep the annotations of an already generated drawing SVG up to date, in memory.

Create Drawing writes annotations as the last layer of the drawing, and keeps a copy of that
layer in its cache. That makes it possible to swap just that layer, leaving the slow linework
and the files on disk alone. Annotations are redrawn in short slices, edited ones first, so
that a busy drawing never blocks Blender.
"""

import io
import json
import time
import traceback
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Optional, Union

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.selector

import bonsai.tool as tool
from bonsai.bim.module.drawing import svgwriter

END = "</svg>"


def get_excluded(
    file: ifcopenshell.file, exclude: str, elements: set[ifcopenshell.entity_instance]
) -> set[ifcopenshell.entity_instance]:
    """Those of the elements that a drawing's Exclude filter matches."""
    try:
        data = json.loads(exclude)
    except ValueError:
        data = None
    if isinstance(data, dict) and "filter_structure" in data:
        return elements & tool.Search.execute_filter_groups_from_json(data, file)
    query = data["query"] if isinstance(data, dict) and "query" in data else exclude
    return ifcopenshell.util.selector.filter_elements(file, query, elements)


def get_annotations(drawing: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
    elements = set(tool.Drawing.get_group_elements(tool.Drawing.get_drawing_group(drawing)) or ())
    if elements and (exclude := ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", "Exclude")):
        # Finding every element in the drawing would give the same result, but takes seconds in a large model.
        elements -= get_excluded(tool.Ifc.get(), exclude, elements)

    return sorted(
        elements,
        key=lambda a: (
            tool.Drawing.get_annotation_z_index(a),
            1 if ifcopenshell.util.element.get_predefined_type(a) == "TEXT" else 0,
            # Deterministic tiebreaker so equal-priority annotations keep a
            # stable order across sessions. Without it the order comes from
            # the set union above, which depends on entity hashes (and thus
            # the file pointer), shuffling annotations between Blender
            # restarts. See #6608.
            a.id(),
        ),
    )


def get_precision(drawing: ifcopenshell.entity_instance) -> tuple[Union[float, None], Union[int, None]]:
    precision = ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", "MetricPrecision")
    if not precision:
        precision = ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", "ImperialPrecision")
    return precision, ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", "DecimalPlaces")


def get_layer_body(svg: str) -> str:
    """The part of a layer's own SVG that Create Drawing copies into the final drawing."""
    return "".join(line for line in svg.splitlines(keepends=True)[2:] if END not in line)


def get_linework_body(svg: str) -> str:
    """The same for linework, which has definitions of its own that aren't needed."""
    lines = []
    is_definition = False
    for line in svg.splitlines(keepends=True)[1:]:
        if END in line:
            continue
        elif "<defs>" in line:
            is_definition = True
        elif "</defs>" in line:
            is_definition = False
        elif not is_definition:
            lines.append(line)
    return "".join(lines)


class Unavailable(Exception):
    """The annotations can't be updated on their own, for a reason the user can act on."""


class AnnotationLayer:
    SLICE = 0.015
    # Redrawing something this slow is noticeable, so it's only done when it was edited itself.
    SLOW = 0.1

    def __init__(self, drawing: ifcopenshell.entity_instance, path: str, source: str):
        self.file = tool.Ifc.get()
        # Nothing from Blender is kept between updates, since undo replaces all of its objects.
        self.drawing_id = drawing.id()
        body = self.read_cache(path, "annotation", get_layer_body)
        if body is None or not source.endswith(body + END):
            raise Unavailable("Create Drawing once to see annotation edits here")
        self.head = source[: len(source) - len(body + END)]
        self.body = body
        linework = self.read_cache(path, "linework", get_linework_body)
        self.linework = linework if linework and self.head.endswith(linework) else None
        self.nodes: dict[int, list] = {}
        self.costs: dict[int, float] = {}
        self.order: list[int] = []
        self.first: list[int] = []  # To redraw before showing anything.
        self.rest: list[int] = []  # Might be affected by an edit elsewhere, such as a tag's text.
        self.writer: Optional[svgwriter.SvgWriter] = None

    def read_cache(self, path: str, layer: str, get_body: Callable[[str], str]) -> Optional[str]:
        name = tool.Drawing.sanitise_filename(f"{self.drawing.Name}-{layer}.svg")
        cache = Path(path).parent / "cache" / name
        return get_body(cache.read_text(encoding="utf-8")) if cache.is_file() else None

    @property
    def drawing(self) -> ifcopenshell.entity_instance:
        return self.file.by_id(self.drawing_id)

    @property
    def has_work(self) -> bool:
        return self.writer is not None and bool(self.first or self.rest)

    def reset(self) -> None:
        """Stop, and forget which annotations are slow, so that the next update redraws every one."""
        self.writer = None
        self.costs = {}

    def start(self, edited: Iterable[int], size: tuple[float, float]) -> None:
        """Begin an update. `size` is the drawing's paper size, which only Create Drawing can change."""
        self.writer = self.create_writer()
        if any(abs(a - b) > 1e-3 for a, b in zip((self.writer.width, self.writer.height), size)):
            self.first, self.rest = [], []
            raise Unavailable("Drawing size or scale has changed: Create Drawing to update")
        self.order = [e.id() for e in self.writer.sort_annotations(get_annotations(self.drawing))]
        self.nodes = {i: nodes for i, nodes in self.nodes.items() if i in set(self.order)}
        urgent = {*edited, *self.first}
        self.first = [i for i in self.order if i in urgent or i not in self.nodes]
        self.rest = [i for i in self.order if i not in set(self.first) and self.costs.get(i, 0) < self.SLOW]
        if not self.first and not self.rest:
            self.rest = self.order[:1]  # Something may have been removed, which needs composing too.

    def create_writer(self) -> svgwriter.SvgWriter:
        camera = tool.Ifc.get_object(self.drawing)
        diagram_scale = tool.Drawing.get_diagram_scale(camera)
        human_scale = diagram_scale["HumanScale"]
        if ifcopenshell.util.element.get_pset(self.drawing, "EPset_Drawing", "IsNTS"):
            human_scale = "NTS"
        width, height = tool.Drawing.get_camera_dimensions(camera)
        writer = svgwriter.SvgWriter(
            camera_width=width,
            camera_height=height,
            camera=camera,
            camera_projection=camera.matrix_world.to_quaternion() @ svgwriter.Vector((0, 0, -1)),
            scale=tool.Drawing.get_scale_ratio(diagram_scale["Scale"]),
            human_scale=human_scale,
        )
        writer.setup_drawing_resource_paths(self.drawing)
        writer.metadata = tool.Drawing.get_drawing_metadata(self.drawing)
        writer.precision, writer.decimal_places = get_precision(self.drawing)
        return writer.create_blank_svg("")

    def step(self) -> Optional[str]:
        """Redraw for a moment. Returns the whole drawing's SVG once there's something new to show."""
        deadline = time.perf_counter() + self.SLICE
        queue = self.first or self.rest
        while queue:
            self.draw(queue.pop(0))
            if time.perf_counter() > deadline:
                break
        return None if queue else self.compose()

    def draw(self, element_id: int) -> None:
        start = time.perf_counter()
        elements = self.writer.svg.elements
        count = len(elements)
        try:
            self.writer.draw_annotation(self.file.by_id(element_id))
            self.nodes[element_id] = elements[count:]
        except Exception:
            # Keep the last good version of whatever can't be drawn.
            traceback.print_exc()
            self.nodes.setdefault(element_id, [])
        del elements[count:]
        self.costs[element_id] = time.perf_counter() - start

    def compose(self) -> Optional[str]:
        elements = self.writer.svg.elements
        count = len(elements)
        for element_id in self.order:
            elements.extend(self.nodes[element_id])
        self.writer.draw_measureit_arch_dimension_annotations()
        output = io.StringIO()
        self.writer.svg.write(output, pretty=True)
        del elements[count:]
        body = get_layer_body(output.getvalue())
        if body == self.body:
            return None
        self.body = body
        return self.head + body + END
