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

import json

import ifcopenshell.util.doc as subject
import test.bootstrap


class TestDoc(test.bootstrap.IFC4):
    def test_schema_doc_lookups_and_inverse_attributes(self, monkeypatch, tmp_path):
        schema_dir = tmp_path / "schema"
        schema_dir.mkdir()

        def _ent(desc, attrs=None, ptypes=None):
            data = {
                "description": desc,
                "spec_url": "https://example.invalid/spec",
                "attributes": attrs or {},
            }
            if ptypes:
                data["predefined_types"] = ptypes
            return data

        entities_data = {
            "IfcRoot": _ent("Root entity.", {"GlobalId": "Unique identifier."}),
            "IfcObjectDefinition": _ent("Object definition."),
            "IfcObject": _ent("Object."),
            "IfcProduct": _ent("Product."),
            "IfcElement": _ent("Element."),
            "IfcBuildingElement": _ent("Building element."),
            "IfcWall": _ent(
                "A vertical construction element.",
                {"Name": "Wall name."},
                {"SOLIDWALL": "Solid masonry or concrete wall."},
            ),
        }
        props_data = {
            "Pset_WallCommon": {
                "description": "Common wall properties.",
                "spec_url": "https://example.invalid/Pset_WallCommon",
                "properties": {"IsExternal": "True if exterior."},
            }
        }
        types_data = {
            "IfcLabel": {
                "description": "String label type.",
                "spec_url": "https://example.invalid/IfcLabel",
            }
        }
        suggestions_data = {
            "IfcWall": {"name": "Standard Wall", "predefined_type": "SOLIDWALL"},
        }

        stub_files = {}
        for ver in ("IFC2X3", "IFC4", "IFC4X3"):
            prefix = ver.lower()
            ent_p = schema_dir / f"{prefix}_entities.json"
            prop_p = schema_dir / f"{prefix}_properties.json"
            typ_p = schema_dir / f"{prefix}_types.json"
            sug_p = schema_dir / "ifc_classes_suggestions.json"
            ent_p.write_text(json.dumps(entities_data), encoding="utf-8")
            prop_p.write_text(json.dumps(props_data), encoding="utf-8")
            typ_p.write_text(json.dumps(types_data), encoding="utf-8")
            sug_p.write_text(json.dumps(suggestions_data), encoding="utf-8")
            stub_files[ver] = {
                "entities": ent_p,
                "properties": prop_p,
                "types": typ_p,
                "classes_suggestions": sug_p,
            }

        monkeypatch.setattr(subject, "SCHEMA_FILES", stub_files)
        monkeypatch.setattr(subject, "db", None)
        monkeypatch.setattr(
            subject,
            "schema_by_name",
            {"IFC2X3": None, "IFC4": None, "IFC4X3": None},
        )

        loaded_db = subject.get_db("IFC4")
        assert loaded_db is not None
        assert subject.get_class_suggestions("IFC4", "IfcWall") == {
            "name": "Standard Wall",
            "predefined_type": "SOLIDWALL",
        }

        wall_doc_non_rec = subject.get_entity_doc("IFC4", "IfcWall", recursive=False)
        assert wall_doc_non_rec["attributes"] == {"Name": "Wall name."}

        wall_doc_rec = subject.get_entity_doc("IFC4", "IfcWall", recursive=True)
        assert "Name" in wall_doc_rec["attributes"]
        assert "GlobalId" in wall_doc_rec["attributes"]

        assert (
            subject.get_attribute_doc("IFC4", "IfcWall", "GlobalId", recursive=True)
            == "Unique identifier."
        )
        assert (
            subject.get_predefined_type_doc("IFC4", "IfcWall", "SOLIDWALL")
            == "Solid masonry or concrete wall."
        )
        assert (
            subject.get_property_set_doc("IFC4", "Pset_WallCommon")["description"]
            == "Common wall properties."
        )
        assert (
            subject.get_property_doc("IFC4", "Pset_WallCommon", "IsExternal")
            == "True if exterior."
        )
        assert (
            subject.get_type_doc("IFC4", "IfcLabel")["description"]
            == "String label type."
        )

        schema = subject.get_schema_by_name("IFC4")
        wall_decl = schema.declaration_by_name("IfcWall")
        inv_attrs = subject.get_inverse_attributes(wall_decl)
        assert isinstance(inv_attrs, list)

    def test_doc_extractor_text_cleaning(self):
        extractor = subject.DocExtractor()
        assert (
            extractor.clean_highlighted_words("A _bold_ and **strong** word")
            == "A bold and strong word"
        )
