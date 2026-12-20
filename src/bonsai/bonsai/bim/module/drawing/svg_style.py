# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026 Bonsai Contributors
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

# This file was generated with the assistance of an AI coding tool.

"""Read the subset of drawing stylesheets and markers.svg needed to draw annotations in the viewport.

Pure Python (no bpy), so it can be unit tested without Blender.
Coordinates are 2D tuples. Marker geometry is placed in a y-up space (Blender window space).
"""

import functools
import math
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Literal, NamedTuple, Optional, Union

Point = tuple[float, float]
Vertex = tuple[float, float, float]
Colour = tuple[float, float, float, float]

INHERITED_PROPERTIES = (
    "stroke-width",
    "font-size",
    "font-family",
    "fill",
    "stroke",
    "stroke-opacity",
    "stroke-dasharray",
)
PRESENTATION_ATTRIBUTES = ("stroke-width", "fill", "stroke")
CIRCLE_SEGMENTS = 24
# The viewport has no paper, so fills that only mask it are not drawn.
UNPAINTED_FILLS = ("none", "transparent", "white", "#fff", "#ffffff", "rgb(255,255,255)")

_SELECTOR_RE = re.compile(r"^(\*|[A-Za-z][\w-]*)?((?:\.[\w-]+)*)$")
_PATH_TOKEN_RE = re.compile(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_NUMBER_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_URL_RE = re.compile(r"url\(\s*['\"]?#([^'\")\s]+)['\"]?\s*\)")
_HEX_RE = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{6})$")
_RGB_RE = re.compile(r"^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$")
NAMED_COLOURS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "green": (0, 128, 0),
    "blue": (0, 0, 255),
    "grey": (128, 128, 128),
    "gray": (128, 128, 128),
    "yellow": (255, 255, 0),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "orange": (255, 165, 0),
}


@dataclass
class CssRule:
    tag: Optional[str]
    classes: frozenset[str]
    order: int
    declarations: dict[str, str]

    @property
    def specificity(self) -> tuple[int, int]:
        return (len(self.classes), 1 if self.tag else 0)

    def matches(self, tag: str, classes: set[str]) -> bool:
        return (self.tag is None or self.tag == tag) and self.classes <= classes


@dataclass
class Shape:
    points: list[Point]
    closed: bool
    width: float
    stroked: bool = True
    filled: bool = False


@dataclass
class Marker:
    id: str
    # Relative to the marker's reference point, in marker units, SVG y-down.
    shapes: list[Shape]
    orient: str = "0"
    units: Literal["strokeWidth", "userSpaceOnUse"] = "strokeWidth"
    _segments: Optional[dict[float, list[Point]]] = field(default=None, repr=False)
    _triangles: Optional[list[Point]] = field(default=None, repr=False)

    def get_segments(self) -> dict[float, list[Point]]:
        """Stroked shapes flattened to line segment end point pairs, grouped by stroke width."""
        if self._segments is None:
            self._segments = {}
            for shape in self.shapes:
                if not shape.stroked:
                    continue
                points = shape.points + shape.points[:1] if shape.closed else shape.points
                pairs = self._segments.setdefault(shape.width, [])
                for p0, p1 in zip(points, points[1:]):
                    pairs.extend((p0, p1))
        return self._segments

    def get_triangles(self) -> list[Point]:
        """Filled shapes triangulated, three points per triangle."""
        if self._triangles is None:
            self._triangles = [p for shape in self.shapes if shape.filled for p in triangulate(shape.points)]
        return self._triangles


def parse_declarations(text: str) -> dict[str, str]:
    declarations = {}
    for declaration in text.split(";"):
        name, sep, value = declaration.partition(":")
        if not sep:
            continue
        value = value.replace("!important", "").strip()
        if name.strip() and value:
            declarations[name.strip().lower()] = value
    return declarations


def parse_selector(selector: str) -> Optional[tuple[Optional[str], frozenset[str]]]:
    """Parse a compound selector like ``text.GRID`` or ``.a.b``. Anything with combinators,
    ids, attributes or pseudo-classes is unsupported and returns None."""
    match = _SELECTOR_RE.match(selector.strip())
    if not match or not selector.strip():
        return None
    tag, classes = match.groups()
    return (None if tag in (None, "*") else tag, frozenset(c for c in classes.split(".") if c))


def parse_css(text: str, start_order: int = 0) -> list[CssRule]:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rules = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        declarations = parse_declarations(body)
        if not declarations:
            continue
        for selector in selectors.split(","):
            if parsed := parse_selector(selector):
                rules.append(CssRule(parsed[0], parsed[1], start_order + len(rules), declarations))
    return rules


def compute_style(
    rules: list[CssRule],
    tag: str,
    classes: Union[list[str], set[str], tuple[str, ...]],
    inline_style: str = "",
    presentation: Optional[dict[str, str]] = None,
    parent: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Inheritance < presentation attributes < stylesheet rules (by specificity, then order) < inline style."""
    style = {k: v for k, v in (parent or {}).items() if k in INHERITED_PROPERTIES}
    style.update(presentation or {})
    classes = set(classes)
    for rule in sorted((r for r in rules if r.matches(tag, classes)), key=lambda r: (r.specificity, r.order)):
        style.update(rule.declarations)
    style.update(parse_declarations(inline_style))
    return style


def parse_length(value: Optional[str]) -> Optional[float]:
    """Parse a length in user units (unitless or px). Other units are unsupported."""
    if value is None:
        return None
    value = value.strip()
    if value.endswith("px"):
        value = value[:-2]
    try:
        return float(value)
    except ValueError:
        return None


def parse_dasharray(value: Optional[str]) -> Optional[tuple[float, ...]]:
    """Dash and gap lengths of a ``stroke-dasharray``, or None for a solid stroke (also if invalid)."""
    if value is None or value.strip().lower() == "none":
        return None
    lengths = []
    for item in re.split(r"[\s,]+", value.strip()):
        length = parse_length(item)
        if length is None or length < 0:
            return None
        lengths.append(length)
    if not sum(lengths):
        return None
    # An odd count is repeated to make it even, as in SVG.
    return tuple(lengths * 2 if len(lengths) % 2 else lengths)


@functools.cache
def parse_colour(value: Optional[str]) -> Optional[Colour]:
    """RGBA of a CSS colour: ``#rgb``, ``#rrggbb``, ``rgb(r, g, b)`` or a basic name; None if unsupported."""
    value = (value or "").strip().lower()
    if match := _HEX_RE.match(value):
        digits = match.group(1)
        if len(digits) == 3:
            digits = "".join(c * 2 for c in digits)
        rgb = [int(digits[i : i + 2], 16) for i in (0, 2, 4)]
    elif match := _RGB_RE.match(value):
        rgb = [min(int(c), 255) for c in match.groups()]
    elif value in NAMED_COLOURS:
        rgb = NAMED_COLOURS[value]
    else:
        return None
    return (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1.0)


def parse_url_id(value: Optional[str]) -> Optional[str]:
    if not value or not (match := _URL_RE.search(value)):
        return None
    return match.group(1)


def parse_path(d: str) -> list[tuple[list[Point], bool]]:
    """Parse path data with M/L/H/V/Z commands (absolute and relative) into subpaths.

    :raises ValueError: on unsupported commands or malformed data.
    """
    tokens = _PATH_TOKEN_RE.findall(d)
    subpaths: list[tuple[list[Point], bool]] = []
    current: Optional[list[Point]] = None
    x = y = 0.0
    start = (0.0, 0.0)
    command = None
    i = 0

    def number() -> float:
        nonlocal i
        if i >= len(tokens) or tokens[i].isalpha():
            raise ValueError(f"Missing number in path data: {d}")
        i += 1
        return float(tokens[i - 1])

    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
            if command in "Zz":
                if current is not None:
                    subpaths[-1] = (current, True)
                current = None
                x, y = start
                continue
        elif command is None or command in "Zz":
            raise ValueError(f"Path data must start with a command: {d}")
        if command not in "MmLlHhVv":
            raise ValueError(f"Unsupported path command '{command}'")
        relative = command.islower()
        if command in "Mm":
            dx, dy = number(), number()
            x, y = (x + dx, y + dy) if relative else (dx, dy)
            start = (x, y)
            current = [start]
            subpaths.append((current, False))
            command = "l" if relative else "L"  # Extra coordinate pairs after M are implicit L.
            continue
        if command in "Ll":
            dx, dy = number(), number()
            x, y = (x + dx, y + dy) if relative else (dx, dy)
        elif command in "Hh":
            value = number()
            x = x + value if relative else value
        else:
            value = number()
            y = y + value if relative else value
        if current is None:  # Drawing after Z continues from the closed subpath's start.
            current = [start]
            subpaths.append((current, False))
        current.append((x, y))
    return [(points, closed) for points, closed in subpaths if len(points) > 1]


def _numbers(value: Optional[str]) -> list[float]:
    return [float(n) for n in _NUMBER_RE.findall(value or "")]


def _attr(element: ET.Element, name: str, default: float = 0.0) -> float:
    value = parse_length(element.get(name))
    return default if value is None else value


def _local_name(tag: str) -> str:
    return tag.rpartition("}")[2]


def element_subpaths(element: ET.Element) -> list[tuple[list[Point], bool]]:
    """Return the polylines of a supported shape element, or an empty list if unsupported."""
    tag = _local_name(element.tag)
    if tag == "path":
        return parse_path(element.get("d", ""))
    if tag == "line":
        p0 = (_attr(element, "x1"), _attr(element, "y1"))
        p1 = (_attr(element, "x2"), _attr(element, "y2"))
        return [([p0, p1], False)]
    if tag in ("polygon", "polyline"):
        coords = _numbers(element.get("points"))
        points = list(zip(coords[0::2], coords[1::2]))
        return [(points, tag == "polygon")] if len(points) > 1 else []
    if tag == "circle":
        cx, cy, r = _attr(element, "cx"), _attr(element, "cy"), _attr(element, "r")
        if r <= 0:
            return []
        step = 2 * math.pi / CIRCLE_SEGMENTS
        points = [(cx + r * math.cos(i * step), cy + r * math.sin(i * step)) for i in range(CIRCLE_SEGMENTS)]
        return [(points, True)]
    return []


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def triangulate(points: list[Point]) -> list[Point]:
    """Ear clip a simple polygon (implicitly closed), returning three points per triangle.

    Self-intersecting or degenerate polygons return what could be clipped, possibly nothing.
    """
    points = [p for i, p in enumerate(points) if p != points[i - 1]] if len(points) > 1 else []
    if len(points) < 3:
        return []
    area = sum(p0[0] * p1[1] - p1[0] * p0[1] for p0, p1 in zip(points, points[1:] + points[:1]))
    if abs(area) < 1e-12:
        return []
    sign = 1 if area > 0 else -1
    remaining = list(range(len(points)))
    triangles: list[Point] = []
    while len(remaining) > 3:
        for k, i1 in enumerate(remaining):
            i0, i2 = remaining[k - 1], remaining[(k + 1) % len(remaining)]
            a, b, c = points[i0], points[i1], points[i2]
            if sign * _cross(a, b, c) <= 1e-12:
                continue  # Reflex or collinear.
            # Points on the ear's boundary block it too, or a reflex vertex touching a diagonal is missed.
            if any(
                sign * _cross(a, b, p) >= 0 and sign * _cross(b, c, p) >= 0 and sign * _cross(c, a, p) >= 0
                for p in (points[j] for j in remaining if j not in (i0, i1, i2))
                if p not in (a, b, c)
            ):
                continue
            triangles.extend((a, b, c))
            del remaining[k]
            break
        else:
            return triangles
    triangles.extend(points[i] for i in remaining)
    return triangles


def is_painted_fill(value: Optional[str]) -> bool:
    # SVG fills black unless told otherwise.
    return value is None or value.replace(" ", "").lower() not in UNPAINTED_FILLS


def _collect_shapes(
    element: ET.Element, rules: list[CssRule], parent_style: dict[str, str], shapes: list[Shape]
) -> None:
    if element.get("transform"):
        return  # Transforms are unsupported, so skip rather than misplace the shape.
    tag = _local_name(element.tag)
    presentation = {k: v for k in PRESENTATION_ATTRIBUTES if (v := element.get(k)) is not None}
    style = compute_style(
        rules, tag, element.get("class", "").split(), element.get("style", ""), presentation, parent_style
    )
    if tag == "g":
        for child in element:
            _collect_shapes(child, rules, style, shapes)
        return
    width = parse_length(style.get("stroke-width"))
    width = 1.0 if width is None else width
    stroked = style.get("stroke", "").strip().lower() != "none"
    filled = is_painted_fill(style.get("fill"))
    try:
        subpaths = element_subpaths(element)
    except ValueError:
        return
    shapes.extend(Shape(points, closed, width, stroked, filled) for points, closed in subpaths)


def parse_marker(element: ET.Element, rules: list[CssRule]) -> Marker:
    shapes: list[Shape] = []
    for child in element:
        _collect_shapes(child, rules, {}, shapes)

    ref = (_attr(element, "refX"), _attr(element, "refY"))
    scale = 1.0
    if view_box := _numbers(element.get("viewBox")):
        if len(view_box) == 4 and view_box[2] > 0 and view_box[3] > 0:
            # preserveAspectRatio="xMidYMid meet": uniform scale; translation cancels out around refX/refY.
            width, height = _attr(element, "markerWidth", 3.0), _attr(element, "markerHeight", 3.0)
            scale = min(width / view_box[2], height / view_box[3])
    for shape in shapes:
        shape.points = [((x - ref[0]) * scale, (y - ref[1]) * scale) for x, y in shape.points]
        shape.width *= scale

    units = "userSpaceOnUse" if element.get("markerUnits") == "userSpaceOnUse" else "strokeWidth"
    return Marker(element.get("id", ""), shapes, element.get("orient", "0").strip(), units)


def parse_markers(svg_text: Union[str, bytes], rules: Optional[list[CssRule]] = None) -> dict[str, Marker]:
    """:raises ET.ParseError: if the document is not well formed."""
    root = ET.fromstring(svg_text)
    return {
        marker.get("id"): parse_marker(marker, rules or [])
        for marker in root.iter()
        if _local_name(marker.tag) == "marker" and marker.get("id")
    }


def _direction(p0: Point, p1: Point) -> Optional[Point]:
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length else None


class MarkerInstance(NamedTuple):
    marker: Marker
    anchor: Point
    direction: Point
    position: Literal["start", "mid", "end"]


def get_marker_instances(
    points: list[Point],
    start: Optional[Marker] = None,
    mid: Optional[Marker] = None,
    end: Optional[Marker] = None,
) -> list[MarkerInstance]:
    """Place markers on an open polyline, like SVG does for marker-start/mid/end."""
    if len(points) < 2:
        return []
    instances = []
    if start and (direction := _direction(points[0], points[1])):
        instances.append(MarkerInstance(start, points[0], direction, "start"))
    if mid:
        for i in range(1, len(points) - 1):
            d_in, d_out = _direction(points[i - 1], points[i]), _direction(points[i], points[i + 1])
            if d_in and d_out:
                # orient="auto" on a mid vertex bisects the incoming and outgoing directions.
                direction = _direction((0, 0), (d_in[0] + d_out[0], d_in[1] + d_out[1])) or d_out
                instances.append(MarkerInstance(mid, points[i], direction, "mid"))
    if end and (direction := _direction(points[-2], points[-1])):
        instances.append(MarkerInstance(end, points[-1], direction, "end"))
    return instances


def get_dashes(points: list[Point], dasharray: tuple[float, ...], unit: float = 1.0) -> list[Point]:
    """Start and end point pairs of the dashes along an open polyline, as SVG strokes it with ``dasharray``.

    The pattern starts at the first point and runs on across vertices. ``unit`` is target units per dash unit.
    """
    lengths = [length * unit for length in dasharray]
    dashes = []
    i, remaining = 0, lengths[0]
    for p0, p1 in zip(points, points[1:]):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        segment_length = math.hypot(dx, dy)
        t = 0.0
        while t < segment_length:
            step = min(remaining, segment_length - t)
            if i % 2 == 0 and step > 0:
                t0, t1 = t / segment_length, (t + step) / segment_length
                dashes.append((p0[0] + dx * t0, p0[1] + dy * t0))
                dashes.append((p0[0] + dx * t1, p0[1] + dy * t1))
            t += step
            remaining -= step
            if remaining <= 0:
                i = (i + 1) % len(lengths)
                remaining = lengths[i]
    return dashes


class PlacedMarker(NamedTuple):
    segments: dict[float, list[Vertex]]
    triangles: list[Vertex]


def place_marker(instance: MarkerInstance, unit: float) -> PlacedMarker:
    """Transform marker segments and triangles (see ``Marker``) to a y-up target space, at z = 0.

    ``unit`` is target units per marker unit. Returned widths are in target units too.
    """
    marker = instance.marker
    if marker.orient in ("auto", "auto-start-reverse"):
        dx, dy = instance.direction
        if marker.orient == "auto-start-reverse" and instance.position == "start":
            dx, dy = -dx, -dy
    else:
        # Fixed SVG angles turn clockwise on screen, as SVG is y-down.
        angle = math.radians((_numbers(marker.orient) or [0.0])[0])
        dx, dy = math.cos(angle), -math.sin(angle)
    # Marker +x follows the direction and marker +y (down on screen) is its clockwise normal, (dy, -dx).
    ax, ay = instance.anchor
    xx, xy, yx, yy = unit * dx, unit * dy, unit * dy, -unit * dx
    return PlacedMarker(
        {
            width * unit: [(ax + u * xx + v * yx, ay + u * xy + v * yy, 0.0) for u, v in points]
            for width, points in marker.get_segments().items()
        },
        [(ax + u * xx + v * yx, ay + u * xy + v * yy, 0.0) for u, v in marker.get_triangles()],
    )


@dataclass
class DrawingStyle:
    rules: list[CssRule]
    markers: dict[str, Marker]
    _computed: dict = field(default_factory=dict, repr=False)

    def compute(self, tag: str, classes: Union[list[str], tuple[str, ...]]) -> dict[str, str]:
        key = (tag, tuple(classes))
        if key not in self._computed:
            self._computed[key] = compute_style(self.rules, tag, classes)
        return self._computed[key]

    def get_marker(self, value: Optional[str]) -> Optional[Marker]:
        return self.markers.get(parse_url_id(value) or "")

    def get_stroke_colour(self, tag: str, classes: Union[list[str], tuple[str, ...]], ink: Colour) -> Optional[Colour]:
        """Stroke RGBA of an element, or None if it has no stroke.

        Black, and colours that are missing or unsupported, use ``ink``: the viewport is not white paper.
        """
        element_style = self.compute(tag, classes)
        stroke = element_style.get("stroke")
        if stroke is not None and stroke.strip().lower() == "none":
            return None
        colour = parse_colour(stroke)
        if colour is None or colour[:3] == (0.0, 0.0, 0.0):
            colour = tuple(ink)
        try:
            opacity = float(element_style.get("stroke-opacity", 1.0))
        except ValueError:
            opacity = 1.0
        return (colour[0], colour[1], colour[2], colour[3] * opacity)

    def get_text_style(self, classes: Union[list[str], tuple[str, ...]]) -> dict[str, str]:
        """Style of a ``<text><tspan>`` pair with the same classes, as written by SvgWriter."""
        key = ("tspan", tuple(classes))
        if key not in self._computed:
            self._computed[key] = compute_style(self.rules, "tspan", classes, parent=self.compute("text", classes))
        return self._computed[key]

    def get_text_font_size(self, classes: Union[list[str], tuple[str, ...]]) -> Optional[float]:
        return parse_length(self.get_text_style(classes).get("font-size"))

    def get_text_font_families(self, classes: Union[list[str], tuple[str, ...]]) -> tuple[str, ...]:
        return parse_font_families(self.get_text_style(classes).get("font-family"))


_style_cache: dict[tuple, Optional[DrawingStyle]] = {}


def _file_key(path: Optional[str]) -> Optional[tuple[str, float]]:
    try:
        return (path, os.path.getmtime(path)) if path else None
    except OSError:
        return None


def load_drawing_style(stylesheet_paths: list[str], markers_path: Optional[str]) -> Optional[DrawingStyle]:
    """Load and cache a drawing's stylesheets and markers, keyed by path and mtime.

    Stylesheets cascade in the given order, like SvgWriter concatenates them.
    Returns None if the markers or every stylesheet are missing or unparsable.
    """
    css_keys = tuple(key for path in stylesheet_paths if (key := _file_key(path)))
    markers_key = _file_key(markers_path)
    if not css_keys or not markers_key:
        return None
    cache_key = (css_keys, markers_key)
    if cache_key in _style_cache:
        return _style_cache[cache_key]

    style = None
    try:
        rules = []
        for path, _ in css_keys:
            with open(path, "r", encoding="utf-8") as f:
                rules.extend(parse_css(f.read(), start_order=len(rules)))
        with open(markers_key[0], "rb") as f:
            style = DrawingStyle(rules, parse_markers(f.read(), rules))
    except (OSError, UnicodeDecodeError, ET.ParseError) as e:
        print(f"WARNING. Couldn't read drawing style for the viewport: {e}")
    _style_cache.clear()  # Only the active drawing's style is needed.
    _style_cache[cache_key] = style
    return style


# Generic families map to whatever the SVG renderer prefers, which can't be known here.
GENERIC_FONT_FAMILIES = ("serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui")
REGULAR_SUBFAMILIES = ("regular", "book", "normal", "roman")
FONT_EXTENSIONS = (".ttf", ".otf", ".ttc")


def parse_font_families(value: Optional[str]) -> tuple[str, ...]:
    families = (f.strip().strip("'\"").strip() for f in (value or "").split(","))
    return tuple(f for f in families if f)


def _read_sfnt_names(f, offset: int) -> tuple[set[str], bool]:
    f.seek(offset)
    (num_tables,) = struct.unpack(">4xH6x", f.read(12))
    for _ in range(num_tables):
        tag, _, table_offset, length = struct.unpack(">4sIII", f.read(16))
        if tag == b"name":
            break
    else:
        return set(), False
    f.seek(table_offset)
    table = f.read(length)
    _, count, strings = struct.unpack(">HHH", table[:6])
    families, subfamilies = set(), set()
    for i in range(count):
        platform, _, _, name_id, size, start = struct.unpack(">6H", table[6 + 12 * i : 18 + 12 * i])
        if name_id not in (1, 2, 16, 17) or platform not in (0, 1, 3):
            continue
        raw = table[strings + start : strings + start + size]
        name = raw.decode("mac_roman" if platform == 1 else "utf-16-be", errors="ignore").strip().lower()
        (families if name_id in (1, 16) else subfamilies).add(name)
    return families, bool(subfamilies & set(REGULAR_SUBFAMILIES))


def read_font_names(path: str) -> list[tuple[set[str], bool]]:
    """Family names (lowercase) of each face in a TrueType/OpenType file or collection, and whether it's regular.

    :raises OSError, struct.error: if the file is unreadable or not a font.
    """
    with open(path, "rb") as f:
        if f.read(4) != b"ttcf":
            return [_read_sfnt_names(f, 0)]
        (num_fonts,) = struct.unpack(">4xI", f.read(8))
        offsets = struct.unpack(f">{num_fonts}I", f.read(4 * num_fonts))
        return [_read_sfnt_names(f, offset) for offset in offsets]


_font_dir_index: dict[str, dict[str, str]] = {}


def index_font_dir(directory: str) -> dict[str, str]:
    """Map lowercase family names to font files in a directory tree, preferring regular faces. Cached."""
    if directory in _font_dir_index:
        return _font_dir_index[directory]
    index: dict[str, str] = {}
    regular: set[str] = set()
    for root, _, files in os.walk(directory):
        for name in sorted(files):
            if not name.lower().endswith(FONT_EXTENSIONS):
                continue
            path = os.path.join(root, name)
            try:
                faces = read_font_names(path)
            except (OSError, struct.error):
                continue
            for families, is_regular in faces:
                for family in families:
                    if family not in index or (is_regular and family not in regular):
                        index[family] = path
                        if is_regular:
                            regular.add(family)
    _font_dir_index[directory] = index
    return index


@functools.cache
def find_font_file(families: tuple[str, ...], directories: tuple[str, ...]) -> Optional[str]:
    """The first family found, like an SVG renderer picks from a CSS font-family list. Cached."""
    for family in families:
        if family.lower() in GENERIC_FONT_FAMILIES:
            continue
        for directory in directories:
            if path := index_font_dir(directory).get(family.lower()):
                return path
    return None


@functools.cache
def get_system_font_dirs() -> tuple[str, ...]:
    """Font directories an SVG renderer on this system would search."""
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        dirs = [
            os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
        ]
    elif sys.platform == "darwin":
        dirs = ["/System/Library/Fonts", "/Library/Fonts", os.path.join(home, "Library", "Fonts")]
    else:
        dirs = [
            "/usr/share/fonts",
            "/usr/local/share/fonts",
            os.path.join(home, ".local/share/fonts"),
            os.path.join(home, ".fonts"),
        ]
    return tuple(d for d in dirs if os.path.isdir(d))
