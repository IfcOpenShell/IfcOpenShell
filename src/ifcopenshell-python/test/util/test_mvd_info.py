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

import pytest

import ifcopenshell
import ifcopenshell.util.mvd_info as subject
import test.bootstrap


class TestMvdInfo(test.bootstrap.IFC4):
    def test_parse_mvd_and_kv_parser(self):
        if not subject.LARK_AVAILABLE:
            assert subject.parse_mvd(["ViewDefinition [ReferenceView]"]) is None
            return

        parsed = subject.parse_mvd(
            [
                "ViewDefinition [CoordinationView, DesignTransferView]",
                "Comment [Initial model]",
                "ExchangeRequirement [Architectural]",
                "Option [Mode: Fast; Layers: A, B]",
                "CustomTag [KeyOne: Val1; KeyTwo: X, Y]",
            ]
        )
        assert parsed.view_definitions == ["CoordinationView", " DesignTransferView"]
        assert parsed.comments == "Initial model"
        assert parsed.exchange_requirements == "Architectural"
        assert parsed.options == {"Mode": "Fast", "Layers": ["A", "B"]}
        assert "view_definitions" in parsed.keywords
        assert getattr(parsed, "customtag", None) == {
            "KeyOne": "Val1",
            "KeyTwo": ["X", "Y"],
        }

        empty = subject.parse_mvd([])
        assert empty.view_definitions is None

        invalid = subject.parse_mvd(["@@@invalid@@@"])
        assert invalid.view_definitions is None

        assert subject.parse_semicolon_separated_kv("plain text without colon") is None
        assert subject.parse_semicolon_separated_kv("A: 1; B: x, y") == {
            "A": "1",
            "B": ["x", "y"],
        }

    def test_mvd_info_properties_auto_commit_list_and_dictionary_handler(self):
        if not subject.LARK_AVAILABLE:
            pytest.skip("lark not installed")

        ifc_file = ifcopenshell.file(schema="IFC4")
        ifc_file.header.file_description.description = (
            "ViewDefinition [CoordinationView]",
            "Comment [Draft]",
            "ExchangeRequirement [Structural]",
            "Option [Detail: High]",
            "ProjectMeta [Phase: Concept; Tags: T1]",
        )
        info = subject.MvdInfo(ifc_file.header)

        assert list(info.view_definitions) == ["CoordinationView"]
        info.view_definitions.append("ReferenceView")
        assert "ViewDefinition [CoordinationView,ReferenceView]" in info.description

        info.view_definitions = ["DesignTransferView"]
        assert "ViewDefinition [DesignTransferView]" in info.description

        assert list(info.comments) == ["Draft"]
        info.comments = ["Final comment"]
        assert "Comment [Final comment]" in info.description

        assert info.exchange_requirements == "Structural"
        info.exchange_requirements = "MEP"
        assert "ExchangeRequirement [MEP]" in info.description

        assert isinstance(info.options, subject.DictionaryHandler)
        info.options["Detail"] = "Low"
        assert "Option [Detail: Low]" in info.description
        del info.options["Detail"]
        assert "Option []" in info.description

        info._ensure_parsed()
        if getattr(info._parsed, "_dynamic", {}).get("projectmeta"):
            dyn = info.projectmeta
            assert isinstance(dyn, subject.DictionaryHandler)
            dyn["Tags"] = ["T1", "T2"]
            assert "ProjectMeta [Phase: Concept; Tags: T1, T2]" in info.description
            assert "ProjectMeta" in dir(info)

        with pytest.raises(AttributeError):
            _ = info.nonexistent_dynamic_attr

    def test_auto_commit_list_mutations(self):
        commits = []
        lst = subject.AutoCommitList(
            ["a", "b"], callback=lambda: commits.append("commit")
        )
        lst.append("c")
        lst.extend(["d"])
        lst.insert(0, "z")
        lst.remove("b")
        lst.pop()
        lst[0] = "x"
        del lst[0]
        lst.clear()
        assert len(commits) == 8
        assert list(lst) == []
