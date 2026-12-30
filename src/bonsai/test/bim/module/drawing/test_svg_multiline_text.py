# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

import xml.etree.ElementTree as ET
from unittest import mock

import svgwrite
from mathutils import Vector

import bonsai.tool as tool
from bonsai.bim.module.drawing.svgwriter import SvgWriter

SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def draw(literal: str) -> ET.Element:
    writer = SvgWriter.__new__(SvgWriter)
    writer.svg = svgwrite.Drawing()
    writer.raw_width = writer.raw_height = writer.svg_scale = 1
    with (
        mock.patch.object(SvgWriter, "project_point_onto_camera", return_value=Vector((0, 0, 0))),
        mock.patch.object(SvgWriter, "get_empty_object_angle", return_value=0.0),
        mock.patch.object(SvgWriter, "get_attribute_classes", return_value=["Note"]),
        mock.patch.object(tool.Ifc, "get_entity"),
        mock.patch.multiple(
            tool.Drawing,
            get_text_literal=mock.Mock(return_value=[mock.Mock(Literal=literal, BoxAlignment="middle-right")]),
            get_assigned_product=mock.Mock(return_value=None),
            get_annotation_symbol=mock.Mock(return_value=None),
            get_newline_at=mock.Mock(return_value=0),
            replace_text_literal_variables=mock.Mock(side_effect=lambda text, _: text),
        ),
    ):
        writer.draw_text_annotation(mock.Mock(), Vector((0, 0, 0)))
    return ET.fromstring(writer.svg.tostring()).find("{*}text")


class TestMultilineText:
    def test_indentation_between_lines_has_no_width(self):
        text = draw("FIRST \nSECOND")
        assert text.attrib["style"] == "font-size: 0;"
        assert [tspan.text for tspan in text] == ["FIRST", "SECOND"]

    def test_spaces_around_bold_words_are_kept(self):
        text = draw("some **bold** text\nSECOND")
        assert [(tspan.text, tspan.get(SPACE)) for tspan in text] == [
            ("some ", None),
            ("bold", None),
            (" text", "preserve"),
            ("SECOND", None),
        ]
