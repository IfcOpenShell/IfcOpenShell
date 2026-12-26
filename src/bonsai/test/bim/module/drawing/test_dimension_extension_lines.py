# This file was generated with the assistance of an AI coding tool.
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

import bpy
import pytest
from mathutils import Vector

import bonsai.tool as tool
from bonsai.bim.module.drawing import svgwriter
from bonsai.bim.module.drawing.helper import get_extension_line, is_same_direction

CLASSES = ["GlobalId-0123456789abcdefghijkl", "IfcAnnotation", "PredefinedType-DIMENSION", "oblique"]


def approx(vector, expected):
    return tuple(vector) == pytest.approx(expected)


class TestGetExtensionLine:
    def test_runs_from_the_measured_point_back_to_the_vertex(self):
        start, end = get_extension_line(Vector((10, 5)), Vector((0, 1)), 4.0)
        assert approx(start, (10, 9))
        assert approx(end, (10, 5))

    def test_a_negative_length_runs_to_the_right(self):
        start, end = get_extension_line(Vector((10, 5)), Vector((0, 1)), -4.0)
        assert approx(start, (10, 1))
        assert approx(end, (10, 5))

    def test_the_gap_is_left_clear_at_the_measured_point(self):
        start, end = get_extension_line(Vector((10, 5)), Vector((0, 1)), -4.0, gap=1.5)
        assert approx(start, (10, 2.5))
        assert approx(end, (10, 5))

    def test_the_perpendicular_is_normalised(self):
        start, _ = get_extension_line(Vector((0, 0)), Vector((0, 3)), 2.0)
        assert approx(start, (0, 2))

    @pytest.mark.parametrize("length", (0.0, 1.5, -1.5, 1.0))
    def test_nothing_is_drawn_without_more_length_than_the_gap(self, length):
        assert get_extension_line(Vector((0, 0)), Vector((0, 1)), length, gap=1.5) is None

    def test_nothing_is_drawn_for_a_zero_length_segment(self):
        assert get_extension_line(Vector((0, 0)), Vector((0, 0)), 4.0) is None


class TestIsSameDirection:
    def test_same(self):
        assert is_same_direction(Vector((1, 0, 0)), Vector((1, 0, 0)))

    def test_single_precision_noise_along_one_line_is_the_same_direction(self):
        # two segments of one straight string far from the origin, as Blender stores them
        a = (Vector((20.123457, 7.0, 0)) - Vector((10.0, 7.0, 0))).normalized()
        b = (Vector((30.987654, 7.0000005, 0)) - Vector((20.123457, 7.0, 0))).normalized()
        assert is_same_direction(a, b)

    @pytest.mark.parametrize("other", ((-1, 0, 0), (0, 1, 0), (0.7071, 0.7071, 0), (1, 0.0035, 0), (0, 0, 0)))
    def test_different(self, other):
        assert not is_same_direction(Vector((1, 0, 0)), Vector(other).normalized())


@pytest.fixture
def writer():
    """An SvgWriter at 1:50 whose camera sees the XY plane unchanged, centred on the origin."""
    writer = svgwriter.SvgWriter(
        camera_width=10.0, camera_height=10.0, camera=None, camera_projection=Vector((0, 0, -1)), scale=1 / 50
    )
    writer.create_blank_svg("unused.svg")  # nothing is written until save()
    writer.precision = None
    writer.decimal_places = None
    writer.project_point_onto_camera = lambda point: point.copy()
    return writer


def approx_list(expected):
    return [pytest.approx(item) for item in expected]


def lines(writer):
    return [e for e in writer.svg.elements if e.elementname == "line"]


def end_points(line):
    return (line["x1"], line["y1"], line["x2"], line["y2"])


class TestDrawDimensionAnnotation:
    def test_draws_no_extension_lines_by_default(self, writer):
        writer.draw_dimension_annotation(Vector((0, 0, 0)), Vector((2, 0, 0)), CLASSES)
        assert len(lines(writer)) == 1

    def test_draws_an_extension_line_at_each_end(self, writer):
        # 1:50 puts 1 m at 20 mm of paper. The paper's y axis points down, so the left of
        # a dimension drawn in +X is up the paper: the start reaches 1 m up to its point,
        # the end 0.5 m down to its point, each stopping 1.5 mm short of it.
        writer.draw_dimension_annotation(
            Vector((0, 0, 0)), Vector((2, 0, 0)), CLASSES, extension_lines=(1.0, -0.5), extension_line_gap=1.5
        )
        dimension, start, end = lines(writer)
        assert end_points(dimension) == pytest.approx((100, 100, 140, 100))
        assert end_points(start) == pytest.approx((100, 81.5, 100, 100))
        assert end_points(end) == pytest.approx((140, 108.5, 140, 100))

    def test_an_extension_line_is_not_styled_as_a_dimension(self, writer):
        writer.draw_dimension_annotation(Vector((0, 0, 0)), Vector((2, 0, 0)), CLASSES, extension_lines=(1.0, None))
        dimension, extension = lines(writer)
        assert dimension["class"] == " ".join(CLASSES)
        assert extension["class"].split() == [
            "GlobalId-0123456789abcdefghijkl",
            "IfcAnnotation",
            "oblique",
            "extension-line",
        ]

    def test_a_zero_length_draws_no_extension_line(self, writer):
        writer.draw_dimension_annotation(Vector((0, 0, 0)), Vector((2, 0, 0)), CLASSES, extension_lines=(0.0, 1.0))
        assert len(lines(writer)) == 2


class TestDrawDimensionAnnotations:
    @pytest.fixture
    def string(self, writer, monkeypatch):
        """A dimension string of four vertices: three in a straight run, then a corner."""
        curve = bpy.data.curves.new("dimension-extension-lines", type="CURVE")
        spline = curve.splines.new("POLY")
        spline.points.add(3)
        for point, co in zip(spline.points, ((0, 0, 0, 1), (1, 0, 0, 1), (3, 0, 0, 1), (3, 2, 0, 1))):
            point.co = co
        obj = bpy.data.objects.new("dimension-extension-lines", curve)

        class Element:
            Description = None

        monkeypatch.setattr(tool.Ifc, "get_entity", lambda obj: Element())
        monkeypatch.setattr(writer, "get_attribute_classes", lambda obj: list(CLASSES))
        self.data = {
            "dimension_style": "arrow",
            "show_description_only": True,
            "suppress_zero_inches": False,
            "text_prefix": "",
            "text_suffix": "",
            "fill_bg": False,
            "custom_unit": "",
            "extension_lines": [1.0, 0.5, 1.0, 0.25],
            "extension_line_gap": 0.0,
        }
        monkeypatch.setattr(svgwriter.DecoratorData, "get_dimension_data", lambda obj: self.data)
        yield obj
        bpy.data.objects.remove(obj)
        bpy.data.curves.remove(curve)

    def extension_lines(self, writer):
        return [end_points(l) for l in lines(writer) if "extension-line" in l["class"].split()]

    def test_a_straight_run_draws_each_vertex_once_and_a_corner_once_per_segment(self, writer, string):
        writer.draw_dimension_annotations(string)
        assert self.extension_lines(writer) == approx_list(
            [
                (100, 80, 100, 100),  # vertex 0, square to the first segment
                (120, 90, 120, 100),  # vertex 1, shared by the first two segments
                (160, 80, 160, 100),  # vertex 2, square to the second segment
                (140, 100, 160, 100),  # vertex 2 again, square to the corner's segment
                (155, 60, 160, 60),  # vertex 3, square to the corner's segment
            ]
        )

    def test_vertices_past_the_list_draw_none(self, writer, string):
        self.data["extension_lines"] = [1.0]
        writer.draw_dimension_annotations(string)
        assert self.extension_lines(writer) == approx_list([(100, 80, 100, 100)])

    def test_no_list_draws_none(self, writer, string):
        self.data["extension_lines"] = []
        writer.draw_dimension_annotations(string)
        assert self.extension_lines(writer) == []
