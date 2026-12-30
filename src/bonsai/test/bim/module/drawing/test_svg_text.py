# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

from pathlib import Path

import pytest

import bonsai.tool as tool
from bonsai.bim.module.drawing import svg_text

CSS = """
@font-face { font-family: Other; }
text, tspan { /* 2.5mm; */ font-family: 'A B', 'C'; font-size: 3px; }
path.title { font-size: 1px; }
g.sheet text { font-size: 2px; }
text.title, tspan.title { font-size: 7px; }
.title.bold { font-weight: bold; }
tspan { font-size: 4px; }
"""


class TestGetDeclarations:
    def test_a_class_wins_over_a_later_rule_for_the_tag(self):
        assert svg_text.get_declarations(CSS, [])["font-size"] == "4px"
        assert svg_text.get_declarations(CSS, ["title"])["font-size"] == "7px"

    def test_only_rules_that_match_are_used(self):
        assert "font-weight" not in svg_text.get_declarations(CSS, ["title"])
        assert svg_text.get_declarations(CSS, ["title", "bold"])["font-weight"] == "bold"
        assert svg_text.get_declarations(CSS, [])["font-family"] == "'A B', 'C'"


FONT = Path(tool.Blender.get_data_dir_path(Path("fonts") / "OpenGost Type B TT.ttf"))


def test_reading_font_metrics():
    assert svg_text.read_font_metrics(str(FONT)) == pytest.approx((843 / 2048, 1687 / 2048))


def test_characters_are_placed_by_the_true_widths_of_the_font():
    font_id, _, _ = svg_text.load_font(str(FONT))
    positions = svg_text.get_positions(font_id, '3/4" OSB/CDX')
    assert len(positions) == 13
    assert positions[-1] == pytest.approx(5.085, abs=0.01)


def test_the_first_installed_font_is_used(monkeypatch):
    monkeypatch.setattr(svg_text, "find_font", lambda family, *_: str(FONT) if family == "C" else None)
    style = svg_text.make_style(CSS + "/* first installed */", ("title",))
    assert (style.size, style.middle, style.top) == pytest.approx((7, 0.206, 0.659), abs=0.001)


def test_no_style_without_a_stylesheet():
    assert svg_text.make_style("", ()) is None
