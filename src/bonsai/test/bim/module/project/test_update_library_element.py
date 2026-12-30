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
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.util.element
import pytest

import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from test.bim.bootstrap import NewIfc

pytestmark = pytest.mark.project


def _write_library(path: Path, description: str, fire_rating: str, global_id: str = "") -> str:
    library = ifcopenshell.api.project.create_file(version=tool.Ifc.get().schema_identifier)
    ifcopenshell.api.root.create_entity(library, ifc_class="IfcProject", name="Library")
    wall_type = ifcopenshell.api.root.create_entity(library, ifc_class="IfcWallType", name="Library Wall")
    wall_type.Description = description
    if global_id:
        wall_type.GlobalId = global_id
    material = ifcopenshell.api.material.add_material(library, name="Library Concrete")
    ifcopenshell.api.material.assign_material(library, products=[wall_type], material=material)
    pset = ifcopenshell.api.pset.add_pset(library, product=wall_type, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(library, pset=pset, properties={"FireRating": fire_rating})
    library.write(str(path))
    return wall_type.GlobalId


class TestUpdateLibraryElement(NewIfc):
    @pytest.fixture(autouse=True)
    def appended_type(self, setup, tmp_path):
        self.path = tmp_path / "Library.ifc"
        self.global_id = _write_library(self.path, "v1", "1HR")
        assert bpy.ops.bim.select_library_file(filepath=str(self.path)) == {"FINISHED"}
        definition = IfcStore.library_file.by_guid(self.global_id).id()
        assert bpy.ops.bim.append_library_element(definition=definition) == {"FINISHED"}
        self.old_obj_name = tool.Ifc.get_object(tool.Ifc.get().by_guid(self.global_id)).name

    def change_library(self) -> int:
        _write_library(self.path, "v2", "2HR", global_id=self.global_id)
        assert bpy.ops.bim.select_library_file(filepath=str(self.path)) == {"FINISHED"}
        return IfcStore.library_file.by_guid(self.global_id).id()

    def test_updates_the_type_and_its_blender_object(self):
        definition = self.change_library()

        assert bpy.ops.bim.update_library_element(definition=definition) == {"FINISHED"}

        element = tool.Ifc.get().by_guid(self.global_id)
        assert element.Description == "v2"
        assert ifcopenshell.util.element.get_psets(element)["Pset_WallCommon"]["FireRating"] == "2HR"
        obj = tool.Ifc.get_object(element)
        assert obj and tool.Ifc.get_entity(obj) == element
        library_walls = [e for e in tool.Ifc.get().by_type("IfcWallType") if e.Name == "Library Wall"]
        assert library_walls == [element]
        assert len([o for o in bpy.data.objects if o.name == self.old_obj_name]) <= 1

    def test_updates_from_a_loaded_library_that_is_not_active(self):
        _write_library(self.path, "v2", "2HR", global_id=self.global_id)
        other = self.path.with_name("Other.ifc")
        _write_library(other, "other", "0HR")
        result = bpy.ops.bim.select_library_file(
            directory=str(self.path.parent),
            files=[{"name": other.name}, {"name": self.path.name}],
            filepath=str(other),
        )
        assert result == {"FINISHED"}
        library_path = next(p for p in IfcStore.library_files if Path(p).name == self.path.name)
        assert IfcStore.library_path != library_path
        definition = IfcStore.library_files[library_path].by_guid(self.global_id).id()

        result = bpy.ops.bim.update_library_element(definition=definition, library_path=library_path)

        assert result == {"FINISHED"}
        element = tool.Ifc.get().by_guid(self.global_id)
        assert element.Description == "v2"
        assert tool.Ifc.get_object(element)

    def test_dialog_choices_are_passed_on(self):
        definition = self.change_library()

        result = bpy.ops.bim.update_library_element(
            definition=definition, attributes="PROJECT", property_sets="PROJECT"
        )

        assert result == {"FINISHED"}
        element = tool.Ifc.get().by_guid(self.global_id)
        assert element.Description == "v1"
        assert ifcopenshell.util.element.get_psets(element)["Pset_WallCommon"]["FireRating"] == "1HR"

    def test_an_asset_not_in_the_project_is_refused(self):
        path = self.path.with_name("Other.ifc")
        _write_library(path, "v1", "1HR")
        assert bpy.ops.bim.select_library_file(filepath=str(path)) == {"FINISHED"}
        definition = IfcStore.library_file.by_type("IfcWallType")[0].id()

        with pytest.raises(RuntimeError, match="isn't in the project yet"):
            bpy.ops.bim.update_library_element(definition=definition)

    def test_openings_are_regenerated_after_the_type_has_its_blender_object(self, monkeypatch):
        from bonsai.bim.module.model.opening import FilledOpeningGenerator

        project_type = tool.Ifc.get().by_guid(self.global_id)
        wall = ifcopenshell.api.root.create_entity(tool.Ifc.get(), ifc_class="IfcWall")
        ifcopenshell.api.type.assign_type(tool.Ifc.get(), related_objects=[wall], relating_type=project_type)
        calls = []

        def record(generator, usecase_path, ifc_file, settings):
            relating_type = settings["relating_type"]
            calls.append((relating_type, list(settings["related_objects"]), tool.Ifc.get_object(relating_type)))

        monkeypatch.setattr(FilledOpeningGenerator, "regenerate_from_type", record)
        definition = self.change_library()

        assert bpy.ops.bim.update_library_element(definition=definition) == {"FINISHED"}

        element = tool.Ifc.get().by_guid(self.global_id)
        assert len(calls) == 1
        relating_type, related_objects, type_obj = calls[0]
        assert relating_type == element and related_objects == [wall] and type_obj is not None

    def test_the_dialog_draws_every_choice(self):
        from bonsai.bim.module.project.operator import UpdateLibraryElement

        class Layout:
            def __init__(self, drawn):
                self.drawn = drawn

            def label(self, text="", icon="NONE"):
                self.drawn.append(text)

            def prop(self, data, prop_name, **kwargs):
                self.drawn.append(prop_name)

            def split(self, factor=0.5):
                return self

            def row(self, align=False):
                return self

        drawn: list[str] = []
        operator = type("Stub", (), {})()
        operator.layout = Layout(drawn)
        operator.definition = IfcStore.library_file.by_guid(self.global_id).id()
        operator.library_path = ""
        for name in ("attributes", "geometry", "materials", "profiles", "styles", "property_sets", "classifications"):
            setattr(operator, name, "LIBRARY")
        operator.get_project_element = lambda: UpdateLibraryElement.get_project_element(operator)
        operator.draw_choice = lambda layout, name: UpdateLibraryElement.draw_choice(operator, layout, name)

        UpdateLibraryElement.draw(operator, bpy.context)

        assert drawn[1] == "Used by 0 elements"
        for label in ("Attributes", "Geometry", "Material", "Profiles", "Styles", "Property Sets", "Classifications"):
            assert label in drawn
        assert "keep_project_property_sets" in drawn and "keep_project_classifications" in drawn
