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

import importlib.util
import math
import os
from pathlib import Path

import pytest

BONSAI = Path(__file__).parents[4] / "bonsai"
ASSETS = BONSAI / "bim" / "data" / "assets"

# Loaded by path: importing it through bonsai.bim would require bpy.
_spec = importlib.util.spec_from_file_location("svg_style", BONSAI / "bim" / "module" / "drawing" / "svg_style.py")
svg_style = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(svg_style)

pytestmark = pytest.mark.drawing


def approx_points(points):
    return [pytest.approx((*p, 0.0), abs=1e-9) for p in points]


class TestParseCss:
    def test_compound_and_grouped_selectors(self):
        rules = svg_style.parse_css("/* c { x: 1 } */ text, tspan.GRID { font-size: 4px; } .a.b { stroke-width: 2 }")
        assert [(r.tag, r.classes) for r in rules] == [
            ("text", frozenset()),
            ("tspan", frozenset({"GRID"})),
            (None, frozenset({"a", "b"})),
        ]

    def test_unsupported_selectors_are_skipped(self):
        rules = svg_style.parse_css("a text { fill: blue; } a:hover { cursor: pointer; } #id { x: 1 } * { y: 2 }")
        assert [(r.tag, r.classes) for r in rules] == [(None, frozenset())]

    def test_important_is_ignored(self):
        assert svg_style.parse_declarations("fill: blue !important; bad; x:") == {"fill": "blue"}


class TestComputeStyle:
    def test_all_classes_must_match(self):
        rules = svg_style.parse_css(".a { stroke-width: 1 } .a.b { stroke-width: 2 }")
        assert svg_style.compute_style(rules, "line", ["a"])["stroke-width"] == "1"
        assert svg_style.compute_style(rules, "line", ["a", "b"])["stroke-width"] == "2"

    def test_specificity_beats_order(self):
        rules = svg_style.parse_css(".a.b { stroke-width: 2 } .a { stroke-width: 1 }")
        assert svg_style.compute_style(rules, "line", ["a", "b"])["stroke-width"] == "2"

    def test_later_rule_wins_on_equal_specificity(self):
        rules = svg_style.parse_css(".a { stroke-width: 1 } .b { stroke-width: 2 }")
        assert svg_style.compute_style(rules, "line", ["a", "b"])["stroke-width"] == "2"

    def test_tag_selector(self):
        rules = svg_style.parse_css("path.a { stroke-width: 1 }")
        assert "stroke-width" not in svg_style.compute_style(rules, "line", ["a"])

    def test_precedence(self):
        rules = svg_style.parse_css(".a { stroke-width: 2 }")
        inherited = {"stroke-width": "9", "marker-end": "url(#x)"}
        assert svg_style.compute_style([], "path", [], parent=inherited) == {"stroke-width": "9"}
        assert svg_style.compute_style([], "path", [], presentation={"stroke-width": "3"}, parent=inherited) == {
            "stroke-width": "3"
        }
        assert svg_style.compute_style(rules, "path", ["a"], presentation={"stroke-width": "3"})["stroke-width"] == "2"
        assert svg_style.compute_style(rules, "path", ["a"], "stroke-width: 4")["stroke-width"] == "4"


class TestParsePath:
    def test_absolute(self):
        assert svg_style.parse_path("M 0 0 L 10 0 H 20 V 5 Z") == [([(0, 0), (10, 0), (20, 0), (20, 5)], True)]

    def test_relative_and_implicit_lineto(self):
        assert svg_style.parse_path("m1,1 2,0 v2 h-2 z") == [([(1, 1), (3, 1), (3, 3), (1, 3)], True)]

    def test_compact_numbers(self):
        assert svg_style.parse_path("M0-1L.5.5") == [([(0, -1), (0.5, 0.5)], False)]

    def test_multiple_subpaths(self):
        assert svg_style.parse_path("M 0 0 L 1 0 M 5 5 L 6 5") == [([(0, 0), (1, 0)], False), ([(5, 5), (6, 5)], False)]

    def test_draw_after_close_starts_at_subpath_start(self):
        assert svg_style.parse_path("M 1 1 L 2 1 Z L 1 5") == [([(1, 1), (2, 1)], True), ([(1, 1), (1, 5)], False)]

    @pytest.mark.parametrize("d", ["M 0 0 A 1 1 0 0 1 1 1", "M 0 0 C 1 1 2 2 3 3", "M 0", "0 0 L 1 1"])
    def test_unsupported_or_malformed(self, d):
        with pytest.raises(ValueError):
            svg_style.parse_path(d)


class TestParseMarkers:
    def test_shapes_and_stroke_widths(self):
        rules = svg_style.parse_css(".annotation { stroke-width: 0.3 }")
        markers = svg_style.parse_markers(
            """<svg xmlns="http://www.w3.org/2000/svg">
            <marker id="m" refX="10" refY="15" orient="auto" markerWidth="20" markerHeight="30">
                <g style="stroke-width: 2">
                    <path d="M 0 15 L 20 15" class="annotation" style="stroke-width:1;" />
                    <path d="M 10 0 L 10 30" class="annotation" />
                    <line x1="0" y1="0" x2="1" y2="0" />
                    <polyline points="0,0 1,0 1,1" stroke-width="4" />
                    <circle cx="10" cy="15" r="1" />
                    <path d="M 0 0 A 1 1 0 0 1 1 1" />
                    <path d="M 0 0 L 1 1" transform="rotate(45)" />
                    <rect x="0" y="0" width="1" height="1" />
                </g>
            </marker>
            </svg>""",
            rules,
        )
        marker = markers["m"]
        assert marker.orient == "auto"
        assert marker.units == "strokeWidth"
        assert [(s.width, s.closed, len(s.points)) for s in marker.shapes] == [
            (1.0, False, 2),
            (0.3, False, 2),
            (2.0, False, 2),
            (4.0, False, 3),
            (2.0, True, svg_style.CIRCLE_SEGMENTS),
        ]
        assert marker.shapes[0].points == [(-10, 0), (10, 0)]

    def test_view_box_scales_around_ref(self):
        markers = svg_style.parse_markers(
            """<svg><marker id="m" viewBox="0 0 10 10" markerWidth="5" markerHeight="5" refX="5" refY="5"
            markerUnits="userSpaceOnUse"><path d="M 5 5 L 10 5" style="stroke-width: 2" /></marker></svg>"""
        )
        assert markers["m"].units == "userSpaceOnUse"
        assert markers["m"].shapes[0].points == [(0, 0), (2.5, 0)]
        assert markers["m"].shapes[0].width == 1.0

    def test_default_markers_svg(self):
        rules = svg_style.parse_css((ASSETS / "default.css").read_text(encoding="utf-8"))
        markers = svg_style.parse_markers((ASSETS / "markers.svg").read_bytes(), rules)
        start = markers["dimension-marker-start"]
        assert start.orient == "auto"
        assert [s.width for s in start.shapes] == [1, 1, 3]
        assert start.shapes[2].points == [(-5, 5), (5, -5)]
        # Plan level arcs are unsupported, the rest of the marker still parses.
        assert len(markers["plan-level-marker"].shapes) == 3


def area(triangles):
    return sum(
        abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2
        for a, b, c in zip(triangles[0::3], triangles[1::3], triangles[2::3])
    )


class TestTriangulate:
    def test_triangle(self):
        assert svg_style.triangulate([(0, 0), (1, 0), (0, 1)]) == [(0, 0), (1, 0), (0, 1)]

    @pytest.mark.parametrize("winding", [1, -1])
    def test_concave_polygon_either_winding(self, winding):
        l_shape = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)][::winding]
        triangles = svg_style.triangulate(l_shape)
        assert len(triangles) == 4 * 3
        assert area(triangles) == pytest.approx(3)

    def test_collinear_and_duplicate_points(self):
        triangles = svg_style.triangulate([(0, 0), (1, 0), (1, 0), (2, 0), (2, 2), (0, 2), (0, 0)])
        assert area(triangles) == pytest.approx(4)

    @pytest.mark.parametrize("points", [[], [(0, 0), (1, 1)], [(0, 0), (1, 1), (2, 2)]])
    def test_degenerate(self, points):
        assert svg_style.triangulate(points) == []


class TestFills:
    def parse(self, body, css=""):
        svg = f'<svg><marker id="m">{body}</marker></svg>'
        return svg_style.parse_markers(svg, svg_style.parse_css(css))["m"].shapes

    def test_fill_sources(self):
        shapes = self.parse(
            """<path d="M 0 0 L 1 0 L 0 1" />
            <path d="M 0 0 L 1 0 L 0 1" class="annotation" />
            <path d="M 0 0 L 1 0 L 0 1" class="annotation" style="fill:black;" />
            <path d="M 0 0 L 1 0 L 0 1" fill="white" />
            <g fill="none"><circle cx="0" cy="0" r="1" /></g>""",
            ".annotation { fill: none; }",
        )
        assert [s.filled for s in shapes] == [True, False, True, False, False]

    def test_stroke_none_is_fill_only(self):
        (shape,) = self.parse('<circle cx="5" cy="5" fill="black" stroke="none" r="5"/>')
        marker = svg_style.Marker("m", [shape])
        assert marker.get_segments() == {}
        assert area(marker.get_triangles()) == pytest.approx(math.pi * 25, rel=0.02)

    def test_default_arrow_marker_is_filled(self):
        rules = svg_style.parse_css((ASSETS / "default.css").read_text(encoding="utf-8"))
        markers = svg_style.parse_markers((ASSETS / "markers.svg").read_bytes(), rules)
        assert area(markers["eng-dimension-marker-end"].get_triangles()) == pytest.approx(35)
        assert markers["dimension-marker-end"].get_triangles() == []
        # White fills only mask the paper.
        assert markers["grid-marker"].get_triangles() == []

    def test_triangles_are_placed(self):
        marker = svg_style.Marker("m", [svg_style.Shape([(0, 0), (1, 0), (0, 1)], True, 1, filled=True)], "auto")
        placed = svg_style.place_marker(svg_style.MarkerInstance(marker, (10, 10), (0, 1), "end"), 2)
        assert placed.triangles == approx_points([(10, 10), (10, 12), (12, 10)])


class TestMarkerSegments:
    def test_open_and_closed_strokes_grouped_by_width(self):
        marker = svg_style.Marker(
            "m",
            [
                svg_style.Shape([(0, 0), (1, 0), (1, 1)], False, 1),
                svg_style.Shape([(5, 5), (6, 5), (6, 6)], True, 3),
                svg_style.Shape([(9, 9), (8, 8)], False, 1),
            ],
        )
        assert marker.get_segments() == {
            1: [(0, 0), (1, 0), (1, 0), (1, 1), (9, 9), (8, 8)],
            3: [(5, 5), (6, 5), (6, 5), (6, 6), (6, 6), (5, 5)],
        }


class TestPlaceMarker:
    def marker(self, orient="auto"):
        return svg_style.Marker("m", [svg_style.Shape([(0, 0), (1, 2)], False, 3)], orient)

    def place(self, orient, anchor, direction, position="end", unit=1):
        instance = svg_style.MarkerInstance(self.marker(orient), anchor, direction, position)
        ((width, points),) = svg_style.place_marker(instance, unit).segments.items()
        return width, points

    def test_auto_follows_direction_with_y_down_flipped(self):
        width, points = self.place("auto", (10, 10), (1, 0), unit=2)
        # Marker +y is down on screen, so it is -y in a y-up space.
        assert points == approx_points([(10, 10), (12, 6)])
        assert width == 6

    def test_auto_rotates(self):
        assert self.place("auto", (0, 0), (0, 1))[1] == approx_points([(0, 0), (2, 1)])

    def test_auto_start_reverse(self):
        assert self.place("auto-start-reverse", (0, 0), (1, 0), "start")[1] == approx_points([(0, 0), (-1, 2)])
        assert self.place("auto-start-reverse", (0, 0), (1, 0), "end")[1] == approx_points([(0, 0), (1, -2)])

    def test_fixed_angle_ignores_direction(self):
        # 90 degrees in SVG turns marker +x down and marker +y left on screen.
        assert self.place("90", (0, 0), (1, 0))[1] == approx_points([(0, 0), (-2, -1)])


class TestGetMarkerInstances:
    def test_start_mid_end(self):
        start, mid, end = (svg_style.Marker(n, []) for n in "sme")
        instances = svg_style.get_marker_instances([(0, 0), (10, 0), (10, 10)], start, mid, end)
        assert [(i.marker.id, i.anchor, i.position) for i in instances] == [
            ("s", (0, 0), "start"),
            ("m", (10, 0), "mid"),
            ("e", (10, 10), "end"),
        ]
        assert instances[0].direction == (1, 0)
        assert instances[1].direction == pytest.approx((2**-0.5, 2**-0.5))
        assert instances[2].direction == (0, 1)

    def test_degenerate_segment_has_no_markers(self):
        marker = svg_style.Marker("m", [])
        assert svg_style.get_marker_instances([(1, 1), (1, 1)], marker, marker, marker) == []


class TestDashes:
    def test_parse_dasharray(self):
        assert svg_style.parse_dasharray("3, 2") == (3.0, 2.0)
        assert svg_style.parse_dasharray("12.5 3,3 3") == (12.5, 3.0, 3.0, 3.0)
        assert svg_style.parse_dasharray("1, 2, 3") == (1.0, 2.0, 3.0, 1.0, 2.0, 3.0)

    @pytest.mark.parametrize("value", [None, "none", "0, 0", "3, -2", "3, x"])
    def test_solid_dasharray(self, value):
        assert svg_style.parse_dasharray(value) is None

    def test_dashes_on_a_line(self):
        dashes = svg_style.get_dashes([(0, 0), (12, 0)], (3, 2))
        assert dashes == [(0, 0), (3, 0), (5, 0), (8, 0), (10, 0), (12, 0)]

    def test_pattern_runs_on_across_vertices(self):
        dashes = svg_style.get_dashes([(0, 0), (4, 0), (4, 10)], (3, 2), unit=2)
        assert dashes == [(0, 0), (4, 0), (4, 0), (4, 2), (4, 6), (4, 10)]

    def test_default_dashed_linework(self):
        style = svg_style.load_drawing_style([str(ASSETS / "default.css")], str(ASSETS / "markers.svg"))
        classes = ["GlobalId-x", "IfcAnnotation", "PredefinedType-LINEWORK", "dashed"]
        assert svg_style.parse_dasharray(style.compute("line", classes).get("stroke-dasharray")) == (3.0, 2.0)


class TestDrawingStyle:
    def test_default_dimension_style(self):
        style = svg_style.load_drawing_style([str(ASSETS / "default.css")], str(ASSETS / "markers.svg"))
        classes = ["GlobalId-x", "IfcAnnotation", "PredefinedType-DIMENSION"]
        line = style.compute("line", classes)
        assert style.get_marker(line["marker-start"]).id == "dimension-marker-start"
        assert style.get_marker(line["marker-end"]).id == "dimension-marker-end"
        assert style.get_marker(line.get("marker-mid")) is None
        assert svg_style.parse_length(line["stroke-width"]) == 0.3
        assert style.get_text_font_size(["DIMENSION"]) == 4.13
        assert style.get_text_font_size(["GRID"]) == 8.25

    def test_cascade_and_cache(self, tmp_path):
        base, override, markers = tmp_path / "base.css", tmp_path / "override.css", tmp_path / "markers.svg"
        base.write_text(".PredefinedType-DIMENSION { marker-end: url(#a); }")
        override.write_text(".PredefinedType-DIMENSION { marker-end: url(#b); }")
        markers.write_text('<svg><marker id="a"/><marker id="b"/></svg>')
        paths = [str(base), str(override)]
        style = svg_style.load_drawing_style(paths, str(markers))
        assert style.get_marker(style.compute("line", ["PredefinedType-DIMENSION"])["marker-end"]).id == "b"
        assert svg_style.load_drawing_style(paths, str(markers)) is style

        override.write_text(".PredefinedType-DIMENSION { marker-end: url(#a); }")
        os.utime(override, (0, 12345))
        style = svg_style.load_drawing_style(paths, str(markers))
        assert style.get_marker(style.compute("line", ["PredefinedType-DIMENSION"])["marker-end"]).id == "a"

    def test_missing_or_invalid_files(self, tmp_path):
        css, markers = tmp_path / "a.css", tmp_path / "markers.svg"
        css.write_text(".a { stroke-width: 1 }")
        assert svg_style.load_drawing_style([str(css)], str(tmp_path / "missing.svg")) is None
        assert svg_style.load_drawing_style([str(tmp_path / "missing.css")], str(ASSETS / "markers.svg")) is None
        markers.write_text("<svg><marker")
        assert svg_style.load_drawing_style([str(css)], str(markers)) is None


class TestFonts:
    FONT = BONSAI / "bim" / "data" / "fonts" / "OpenGost Type B TT.ttf"

    def test_parse_font_families(self):
        assert svg_style.parse_font_families(" 'A B', \"C\" ,D, , sans-serif") == ("A B", "C", "D", "sans-serif")
        assert svg_style.parse_font_families(None) == ()

    def test_read_font_names(self):
        assert svg_style.read_font_names(str(self.FONT)) == [({"opengost type b tt"}, True)]

    def test_find_font_file_follows_css_order(self, tmp_path):
        (tmp_path / "sub").mkdir()
        font = tmp_path / "sub" / "any-name.ttf"
        font.write_bytes(self.FONT.read_bytes())
        (tmp_path / "broken.ttf").write_bytes(b"not a font")
        dirs = (str(tmp_path),)
        assert svg_style.find_font_file(("Missing", "sans-serif", "OPENGOST type b tt"), dirs) == str(font)
        assert svg_style.find_font_file(("Missing", "serif"), dirs) is None

    def test_default_dimension_text_families(self):
        style = svg_style.load_drawing_style([str(ASSETS / "default.css")], str(ASSETS / "markers.svg"))
        families = style.get_text_font_families(["DIMENSION"])
        assert families[:2] == ("OpenGost Type B TT", "DejaVu Sans Condensed")


class TestColours:
    INK = (0.9, 0.9, 0.9, 1.0)

    def style(self, css):
        return svg_style.DrawingStyle(svg_style.parse_css(css), {})

    def test_hex_short_and_long(self):
        assert svg_style.parse_colour("#777777") == pytest.approx((0x77 / 255,) * 3 + (1.0,))
        assert svg_style.parse_colour("#f00") == (1.0, 0.0, 0.0, 1.0)

    def test_rgb_and_named(self):
        assert svg_style.parse_colour("rgb(255, 0, 0)") == (1.0, 0.0, 0.0, 1.0)
        assert svg_style.parse_colour("Red") == (1.0, 0.0, 0.0, 1.0)

    def test_none_and_unknown(self):
        assert svg_style.parse_colour("none") is None
        assert svg_style.parse_colour(None) is None
        assert svg_style.parse_colour("hsl(0, 100%, 50%)") is None

    def test_black_is_ink(self):
        assert self.style(".a { stroke: black; }").get_stroke_colour("line", ["a"], self.INK) == self.INK

    def test_missing_or_unknown_stroke_is_ink(self):
        assert self.style(".b { stroke: red; }").get_stroke_colour("line", ["a"], self.INK) == self.INK
        assert self.style(".a { stroke: currentColor; }").get_stroke_colour("line", ["a"], self.INK) == self.INK

    def test_colour_and_opacity(self):
        style = self.style(".a { stroke: #ff0000; stroke-opacity: 0.5; }")
        assert style.get_stroke_colour("line", ["a"], self.INK) == (1.0, 0.0, 0.0, 0.5)

    def test_black_ink_keeps_opacity(self):
        style = self.style(".a { stroke: black; stroke-opacity: 0.4; }")
        assert style.get_stroke_colour("line", ["a"], self.INK) == pytest.approx((0.9, 0.9, 0.9, 0.4))

    def test_stroke_none_is_not_drawn(self):
        assert self.style(".a { stroke: none; }").get_stroke_colour("line", ["a"], self.INK) is None

    def test_default_linework_classes(self):
        style = svg_style.load_drawing_style([str(ASSETS / "default.css")], str(ASSETS / "markers.svg"))
        fine = style.get_stroke_colour("line", ["IfcAnnotation", "PredefinedType-LINEWORK", "fine"], self.INK)
        boundary = style.get_stroke_colour("line", ["IfcAnnotation", "PredefinedType-BOUNDARY"], self.INK)
        assert fine == pytest.approx((0x77 / 255,) * 3 + (1.0,))
        assert boundary == (1.0, 0.0, 0.0, 1.0)
