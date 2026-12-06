# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.

import importlib
import json
import sys
import types

import pytest


def _load_subject(monkeypatch):
    server_mod = types.ModuleType("server")
    server_mod.R = types.SimpleNamespace(type_values={})
    server_mod.get_resource_path = lambda resource, abort_on_error=False: None
    server_mod.process_markdown = lambda resource, mdc: mdc
    server_mod.resource_documentation_builder = lambda resource: types.SimpleNamespace(
        attributes=[]
    )
    monkeypatch.setitem(sys.modules, "server", server_mod)
    sys.modules.pop("ifcopenshell.util.ifc4x3dev_scrape_data_for_docs", None)
    return importlib.import_module("ifcopenshell.util.ifc4x3dev_scrape_data_for_docs")


class TestIfc4x3DevScrapeDataForDocs:
    def test_get_definition_and_type_values(self, monkeypatch):
        subject = _load_subject(monkeypatch)

        md = "# Title\n\nFirst paragraph.\n### Sub\n\n## Second Section\nIgnored."
        assert subject.get_definition_from_md("IfcWall", md) == "First paragraph."
        assert subject.get_definition_from_md("IfcWall", "Single block") == ""

        subject.R.type_values = {"IfcWallTypeEnum": ["SOLIDWALL", "STANDARD"]}
        monkeypatch.setattr(
            subject,
            "process_markdown",
            lambda res, mdc: "<h3>SOLIDWALL</h3><p>Solid wall desc.</p><h3>STANDARD</h3><p>Standard desc.</p>",
        )
        result = subject.get_type_values("IfcWallTypeEnum", "")
        assert result["has_description"] is True
        assert result["schema_values"][0]["name"] == "SOLIDWALL"
        assert "<p>Solid wall desc.</p>" in result["schema_values"][0]["description"]

        subject.R.type_values = {"IfcSimpleEnum": ["OptionA", "OptionB"]}
        simple = subject.get_type_values("IfcSimpleEnum", "")
        assert simple == {
            "number": 0,
            "has_description": False,
            "schema_values": ["OptionA", "OptionB"],
        }
        assert subject.get_type_values("MissingEnum", "") is None

    def test_attributes_resource_path_and_save_entities_data(
        self, monkeypatch, tmp_path
    ):
        subject = _load_subject(monkeypatch)

        monkeypatch.setattr(
            subject,
            "_original_get_resource_path",
            lambda resource, abort_on_error=False: "/docs/IfcMeasureResource/IfcURIReference.md",
        )
        assert (
            subject.get_resource_path("IfcURIReference")
            == "/docs/IfcExternalReferenceResource/IfcURIReference.md"
        )

        md_file = tmp_path / "IfcWall.md"
        md_file.write_text("# IfcWall\n\nWall entity definition.\n", encoding="utf-8")
        enum_file = tmp_path / "IfcWallTypeEnum.md"
        enum_file.write_text("# IfcWallTypeEnum\n\nEnum def.\n", encoding="utf-8")

        def fake_path(resource, abort_on_error=False):
            if resource == "IfcWall":
                return str(md_file)
            if resource == "IfcWallTypeEnum":
                return str(enum_file)
            return None

        monkeypatch.setattr(subject, "get_resource_path", fake_path)
        assert subject.get_description_json("IfcWall") == "Wall entity definition."

        builder = types.SimpleNamespace(
            attributes=[
                ["IfcRoot", 1, "GlobalId", "GUID desc."],
                ["IfcWall", 2, "PredefinedType", ""],
                [
                    "IfcWall",
                    3,
                    ["IfcWallTypeEnum", "IfcWallTypeEnum"],
                    "<p>Type attr.</p>",
                ],
            ]
        )
        monkeypatch.setattr(
            subject, "resource_documentation_builder", lambda resource: builder
        )
        attrs = subject.get_attributes_json("IfcWall")
        assert [a["name"] for a in attrs] == ["PredefinedType", "PredefinedType"]
        assert "A list of types" in attrs[0]["description"]

        subject.R.type_values = {"IfcWallTypeEnum": ["SOLIDWALL"]}
        monkeypatch.setattr(
            subject,
            "process_markdown",
            lambda res, mdc: "<h3>SOLIDWALL</h3><p>Solid wall summary.</p>",
        )
        monkeypatch.setattr(
            subject,
            "get_attributes_json",
            lambda res: [
                {
                    "name": "PredefinedType",
                    "type": "IfcWallTypeEnum",
                    "description": "",
                },
                {
                    "name": "Name",
                    "type": "IfcLabel",
                    "description": "<p>Wall name.</p>",
                },
            ],
        )

        monkeypatch.chdir(tmp_path)
        subject.save_entities_data(["IfcWall", "IfcUnknownEntity"])

        output_path = tmp_path / "entities_description.json"
        assert output_path.exists()
        data = json.loads(output_path.read_text(encoding="utf-8"))
        assert "IfcWall" in data
        assert "IfcUnknownEntity" not in data
        assert data["IfcWall"]["description"] == "Wall entity definition."
        assert data["IfcWall"]["attributes"]["Name"] == "Wall name."
        assert data["IfcWall"]["predefined_types"]["SOLIDWALL"] == "Solid wall summary."

    def test_missing_resource_path_raises(self, monkeypatch):
        subject = _load_subject(monkeypatch)
        monkeypatch.setattr(
            subject, "get_resource_path", lambda resource, abort_on_error=False: None
        )
        with pytest.raises(Exception, match="No resource path found"):
            subject.get_description_json("IfcMissing")
        with pytest.raises(Exception, match="No resource path found"):
            subject.get_predefined_type_values_json("IfcMissingEnum")
