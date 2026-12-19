# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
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
#
# This file was generated with the assistance of an AI coding tool.

from pathlib import Path

import bpy
import ifcopenshell.api.project
import ifcopenshell.api.root
import pytest

import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from test.bim.bootstrap import NewIfc

pytestmark = pytest.mark.project


def _write_library(path: Path, type_names: list[str], declared_in: str = "") -> Path:
    """Write a library of wall types. ``declared_in`` declares the first type in a project library of that name."""
    library_file = ifcopenshell.api.project.create_file(version=tool.Ifc.get().schema_identifier)
    project = ifcopenshell.api.root.create_entity(library_file, ifc_class="IfcProject", name="Library")
    types = [ifcopenshell.api.root.create_entity(library_file, ifc_class="IfcWallType", name=n) for n in type_names]
    if declared_in:
        library = ifcopenshell.api.root.create_entity(library_file, ifc_class="IfcProjectLibrary", name=declared_in)
        ifcopenshell.api.project.assign_declaration(library_file, definitions=[library], relating_context=project)
        ifcopenshell.api.project.assign_declaration(library_file, definitions=[types[0]], relating_context=library)
    library_file.write(str(path))
    return path


def _select(tmp_path: Path, *names: str) -> None:
    op_files = [{"name": name} for name in names]
    result = bpy.ops.bim.select_library_file(directory=str(tmp_path), files=op_files, filepath=str(tmp_path / names[0]))
    assert result == {"FINISHED"}


def _visible(filter_name: str = "") -> list[tuple[str, str, str]]:
    """Rows the library list shows, as (name, element_type, library_name)."""
    props = tool.Project.get_project_props()
    items = props.library_elements
    flags = tool.Project.get_library_filter_flags(items, props.library_breadcrumb, filter_name)
    return [(e.name, e.element_type, e.library_name) for e, flag in zip(items, flags) if flag]


def _row(name: str, library_name: str):
    props = tool.Project.get_project_props()
    return next(e for e in props.library_elements if e.name == name and e.library_name == library_name)


def _open(name: str) -> None:
    row = next(e for e, flag in zip(*_rows_and_flags()) if flag and e.name == name)
    result = bpy.ops.bim.change_library_element(
        element_name=row.name,
        breadcrumb_type=row.element_type,
        library_id=row.ifc_definition_id,
        library_path=row.library_path,
    )
    assert result == {"FINISHED"}


def _rows_and_flags():
    props = tool.Project.get_project_props()
    items = props.library_elements
    return items, tool.Project.get_library_filter_flags(items, props.library_breadcrumb, "")


class TestMultipleLibraryFiles(NewIfc):
    @pytest.fixture(autouse=True)
    def libraries(self, setup, tmp_path):
        self.tmp_path = tmp_path
        _write_library(tmp_path / "LibA.ifc", ["Alpha Wall", "Shared Wall"])
        _write_library(tmp_path / "LibB.ifc", ["Beta Wall", "Shared Panel"], declared_in="Doors")

    def test_selecting_several_files_loads_them_all(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        assert [Path(p).name for p in IfcStore.library_files] == ["LibA.ifc", "LibB.ifc"]
        assert Path(IfcStore.library_path).name == "LibA.ifc"
        assert IfcStore.library_file is IfcStore.library_files[IfcStore.library_path]

    def test_selecting_one_file_replaces_previously_loaded_files(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        _select(self.tmp_path, "LibB.ifc")

        assert [Path(p).name for p in IfcStore.library_files] == ["LibB.ifc"]

    def test_selecting_by_filepath_alone_still_works(self):
        assert bpy.ops.bim.select_library_file(filepath=str(self.tmp_path / "LibB.ifc")) == {"FINISHED"}

        assert [Path(p).name for p in IfcStore.library_files] == ["LibB.ifc"]

    def test_files_are_the_top_level_when_several_are_loaded(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        assert _visible() == [("LibA", "FILE", ""), ("LibB", "FILE", "")]

    def test_one_file_shows_its_own_top_level(self):
        _select(self.tmp_path, "LibB.ifc")

        assert _visible() == [("Unassigned", "LIBRARY", ""), ("Doors", "LIBRARY", "")]

    def test_opening_a_file_shows_its_libraries_and_makes_it_active(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        _open("LibB")

        assert _visible() == [("Unassigned", "LIBRARY", ""), ("Doors", "LIBRARY", "")]
        assert Path(IfcStore.library_path).name == "LibB.ifc"

    def test_clicking_down_to_a_declared_asset_and_back(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        _open("LibB")
        _open("Doors")
        _open("IfcTypeProduct")
        _open("IfcWallType")
        assert _visible() == [("Beta Wall", "ASSET", "LibB")]

        assert bpy.ops.bim.rewind_library() == {"FINISHED"}
        assert _visible() == [("IfcWallType", "CLASS", "")]

    def test_filter_finds_matching_assets_at_any_depth_in_every_file(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        assert _visible("wall") == [
            ("Alpha Wall", "ASSET", "LibA"),
            ("Shared Wall", "ASSET", "LibA"),
            ("Beta Wall", "ASSET", "LibB"),
        ]

    def test_filter_ignores_the_current_level(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        _open("LibA")

        assert ("Beta Wall", "ASSET", "LibB") in _visible("beta")

    def test_filter_works_in_the_class_view_too(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        tool.Project.get_project_props().show_library_tree = False

        assert _visible("shared") == [("Shared Wall", "ASSET", "LibA"), ("Shared Panel", "ASSET", "LibB")]

    def test_append_uses_the_rows_own_file(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        row = _row("Beta Wall", "LibB")
        library_names = {"Alpha Wall", "Shared Wall", "Beta Wall", "Shared Panel"}

        result = bpy.ops.bim.append_library_element(definition=row.ifc_definition_id, library_path=row.library_path)

        assert result == {"FINISHED"}
        appended = {e.Name for e in tool.Ifc.get().by_type("IfcWallType")} & library_names
        assert appended == {"Beta Wall"}
        assert _row("Beta Wall", "LibB").is_appended

    def test_rename_renames_in_the_rows_own_file(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        row = _row("Beta Wall", "LibB")
        library_b = IfcStore.library_files[row.library_path]

        row.name = "Gamma Wall"

        assert library_b.by_id(row.ifc_definition_id).Name == "Gamma Wall"
        assert "Gamma Wall" not in [e.Name for e in IfcStore.library_file.by_type("IfcWallType")]

    def test_set_active_library_file_switches_the_active_library(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        path_b = next(p for p in IfcStore.library_files if Path(p).name == "LibB.ifc")

        assert bpy.ops.bim.set_active_library_file(filepath=path_b) == {"FINISHED"}

        assert IfcStore.library_path == path_b
        assert IfcStore.library_file is IfcStore.library_files[path_b]
        assert len(IfcStore.library_files) == 2

    def test_assets_of_inactive_files_are_not_declarable(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        assert not _row("Shared Panel", "LibB").is_declarable

    def test_declaring_the_last_unassigned_asset_steps_back_to_a_level_that_still_exists(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        _open("LibB")
        _open("Unassigned")
        _open("IfcTypeProduct")
        _open("IfcWallType")
        row = _row("Shared Panel", "LibB")
        assert row.is_declarable

        assert bpy.ops.bim.assign_library_declaration(definition=row.ifc_definition_id) == {"FINISHED"}

        # Unassigned is now empty, so the list steps back to the file's top level.
        assert _visible() == [("Unassigned", "LIBRARY", ""), ("Doors", "LIBRARY", "")]
        assert _row("Doors", "").asset_count == 2

    def test_append_checked_appends_every_checked_asset_from_their_own_files(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")
        props = tool.Project.get_project_props()
        library_names = {"Alpha Wall", "Shared Wall", "Beta Wall", "Shared Panel"}
        _row("Alpha Wall", "LibA").is_checked = True
        _row("Beta Wall", "LibB").is_checked = True

        assert bpy.ops.bim.append_checked_library_elements() == {"FINISHED"}

        appended = {e.Name for e in tool.Ifc.get().by_type("IfcWallType")} & library_names
        assert appended == {"Alpha Wall", "Beta Wall"}
        assert _row("Alpha Wall", "LibA").is_appended and _row("Beta Wall", "LibB").is_appended
        assert not _row("Shared Wall", "LibA").is_appended
        assert not any(e.is_checked for e in props.library_elements)

    def test_append_checked_is_unavailable_when_nothing_is_checked(self):
        _select(self.tmp_path, "LibA.ifc", "LibB.ifc")

        assert not bpy.ops.bim.append_checked_library_elements.poll()
