# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

import json
from types import SimpleNamespace

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import pytest

import bonsai.tool as tool
from bonsai.bim.module.drawing import svg_annotations as subject

LAYER = '<?xml version="1.0"?>\n<svg xmlns="x">\n  <defs/>\n  <path d="{}"/>\n</svg>\n'


class TestGetExcluded:
    @pytest.mark.parametrize(
        "wrap",
        (
            lambda query: query,
            lambda query: json.dumps({"query": query}),
        ),
    )
    def test_only_considers_the_given_elements(self, wrap):
        file = ifcopenshell.file()
        elements = [ifcopenshell.api.root.create_entity(file, ifc_class="IfcAnnotation") for _ in range(3)]
        for element in elements[1:]:
            pset = ifcopenshell.api.pset.add_pset(file, product=element, name="EPset_Status")
            ifcopenshell.api.pset.edit_pset(file, pset=pset, properties={"Status": "NEW"})
        exclude = wrap('IfcObject, "EPset_Status"."Status" = "NEW"')
        assert subject.get_excluded(file, exclude, set(elements[:2])) == {elements[1]}
        assert subject.get_excluded(file, wrap("IfcWall"), set(elements[:2])) == set()


class TestAnnotationLayer:
    @pytest.fixture
    def make(self, tmp_path, monkeypatch):
        drawing = SimpleNamespace(Name="PLAN: A", id=lambda: 1)
        monkeypatch.setattr(tool.Ifc, "get", lambda: SimpleNamespace(by_id=lambda i: drawing))

        def make(source, cached):
            (tmp_path / "cache").mkdir()
            if cached is not None:
                (tmp_path / "cache" / "PLAN A-annotation.svg").write_text(cached, encoding="utf-8")
            return subject.AnnotationLayer(drawing, str(tmp_path / "PLAN A.svg"), source)

        return make

    def test_finds_the_annotations_at_the_end_of_the_drawing(self, make):
        body = subject.get_layer_body(LAYER.format("Ø"))
        assert body == '  <defs/>\n  <path d="Ø"/>\n'
        layer = make(f"<svg>\n<g>linework</g>\n{body}</svg>", LAYER.format("Ø"))
        assert (layer.head, layer.body) == ("<svg>\n<g>linework</g>\n", body)

    @pytest.mark.parametrize("cached", (None, LAYER.format("other")))
    def test_a_cache_that_does_not_belong_to_the_drawing_is_not_used(self, make, cached):
        with pytest.raises(subject.Unavailable):
            make(f"<svg>\n{subject.get_layer_body(LAYER.format('this'))}</svg>", cached)

    def test_finds_the_linework_before_the_annotations(self, make, tmp_path):
        linework = "<?xml?>\n<svg>\n<defs>\n<style/>\n</defs>\n<g>{}</g>\n</svg>\n"
        body = subject.get_layer_body(LAYER.format("Ø"))
        (tmp_path / "cache").mkdir()
        (tmp_path / "cache" / "PLAN A-linework.svg").write_text(linework.format("old"), encoding="utf-8")
        (tmp_path / "cache" / "PLAN A-annotation.svg").write_text(LAYER.format("Ø"), encoding="utf-8")
        old = subject.get_linework_body(linework.format("old"))
        assert old == "<svg>\n<g>old</g>\n"
        drawing = tool.Ifc.get().by_id(1)
        layer = subject.AnnotationLayer(drawing, str(tmp_path / "PLAN A.svg"), f"<svg>\n<image/>\n{old}{body}</svg>")
        assert (layer.head, layer.linework) == (f"<svg>\n<image/>\n{old}", old)
