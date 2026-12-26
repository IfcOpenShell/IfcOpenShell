# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026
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
#
# This file was generated with the assistance of an AI coding tool.

import pytest

import ifcopenshell.api.classification
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.style
import ifcopenshell.api.type
import ifcopenshell.api.unit
import ifcopenshell.util.element
import test.bootstrap


def add_body_context(ifc_file):
    model = ifcopenshell.api.context.add_context(ifc_file, context_type="Model")
    return ifcopenshell.api.context.add_context(
        ifc_file, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )


def make_wall_type(library, thickness=0.2, fire_rating="1HR", description="Library v1"):
    """A layered wall type with a property set, as a library would hold it."""
    wall_type = ifcopenshell.api.root.create_entity(library, ifc_class="IfcWallType", name="WT01")
    wall_type.Description = description
    concrete = ifcopenshell.api.material.add_material(library, name="Concrete", category="concrete")
    layer_set = ifcopenshell.api.material.add_material_set(library, name="LS01", set_type="IfcMaterialLayerSet")
    layer = ifcopenshell.api.material.add_layer(library, layer_set=layer_set, material=concrete)
    layer.LayerThickness = thickness
    ifcopenshell.api.material.assign_material(library, products=[wall_type], material=layer_set)
    pset = ifcopenshell.api.pset.add_pset(library, product=wall_type, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(library, pset=pset, properties={"FireRating": fire_rating})
    return wall_type


class TestUpdateAsset(test.bootstrap.IFC4):
    def setup_library(self, **kwargs):
        self.library = ifcopenshell.api.project.create_file(version=self.file.schema)
        ifcopenshell.api.root.create_entity(self.library, ifc_class="IfcProject")
        self.library_type = make_wall_type(self.library, **kwargs)
        ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        self.project_type = ifcopenshell.api.project.append_asset(
            self.file, library=self.library, element=self.library_type
        )
        self.wall = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
        ifcopenshell.api.type.assign_type(self.file, related_objects=[self.wall], relating_type=self.project_type)

    def change_library(self, thickness=0.3, fire_rating="2HR", description="Library v2"):
        """Rebuild the library's type with new values but the same GlobalId."""
        global_id = self.library_type.GlobalId
        self.library = ifcopenshell.api.project.create_file(version=self.file.schema)
        ifcopenshell.api.root.create_entity(self.library, ifc_class="IfcProject")
        self.library_type = make_wall_type(
            self.library, thickness=thickness, fire_rating=fire_rating, description=description
        )
        self.library_type.GlobalId = global_id

    def update(self, **kwargs):
        return ifcopenshell.api.project.update_asset(
            self.file, library=self.library, element=self.library_type, **kwargs
        )

    def test_the_type_keeps_its_global_id_and_occurrences(self):
        self.setup_library()
        global_id = self.project_type.GlobalId
        self.change_library()

        new = self.update()

        assert self.file.by_type("IfcWallType") == (new,)
        assert new.GlobalId == global_id
        assert ifcopenshell.util.element.get_type(self.wall) == new

    def test_library_attributes_by_default(self):
        self.setup_library()
        self.change_library()

        assert self.update().Description == "Library v2"

    def test_keeping_project_attributes(self):
        self.setup_library()
        self.project_type.Description = "Edited in project"
        self.change_library()

        new = self.update(attributes="PROJECT")

        assert new.Description == "Edited in project"
        assert new.Name == "WT01"

    def test_library_property_sets_replace_project_ones(self):
        self.setup_library()
        ifcopenshell.api.pset.add_pset(self.file, product=self.project_type, name="Project_Only")
        self.change_library()

        new = self.update()

        psets = ifcopenshell.util.element.get_psets(new)
        assert psets["Pset_WallCommon"]["FireRating"] == "2HR"
        assert "Project_Only" not in psets
        assert len(self.file.by_type("IfcPropertySet")) == 1

    def test_keeping_project_property_sets(self):
        self.setup_library()
        self.change_library()

        new = self.update(property_sets="PROJECT")

        assert ifcopenshell.util.element.get_psets(new)["Pset_WallCommon"]["FireRating"] == "1HR"
        assert len(self.file.by_type("IfcPropertySet")) == 1

    def test_keeping_project_only_property_sets_alongside_the_library_ones(self):
        self.setup_library()
        ifcopenshell.api.pset.add_pset(self.file, product=self.project_type, name="Project_Only")
        self.change_library()

        new = self.update(keep_project_property_sets=True)

        psets = ifcopenshell.util.element.get_psets(new)
        assert psets["Pset_WallCommon"]["FireRating"] == "2HR"
        assert "Project_Only" in psets

    def test_library_material_updates_occurrence_layers_and_keeps_their_usage_settings(self):
        self.setup_library()
        usage = ifcopenshell.util.element.get_material(self.wall)
        usage.OffsetFromReferenceLine = -0.05
        self.change_library(thickness=0.3)

        new = self.update()

        usage = ifcopenshell.util.element.get_material(self.wall)
        assert usage.is_a("IfcMaterialLayerSetUsage")
        assert usage.ForLayerSet == ifcopenshell.util.element.get_material(new)
        assert usage.ForLayerSet.MaterialLayers[0].LayerThickness == 0.3
        assert usage.OffsetFromReferenceLine == -0.05
        assert len(self.file.by_type("IfcMaterialLayerSet")) == 1

    def test_keeping_the_project_material(self):
        self.setup_library()
        self.change_library(thickness=0.3)

        new = self.update(materials="PROJECT")

        layer_set = ifcopenshell.util.element.get_material(new)
        assert layer_set.MaterialLayers[0].LayerThickness == 0.2
        assert ifcopenshell.util.element.get_material(self.wall).ForLayerSet == layer_set
        assert len(self.file.by_type("IfcMaterialLayerSet")) == 1

    def test_library_material_definitions_replace_same_named_project_ones_everywhere(self):
        self.setup_library()
        other_type = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSlabType")
        project_concrete = self.file.by_type("IfcMaterial")[0]
        ifcopenshell.api.material.assign_material(self.file, products=[other_type], material=project_concrete)
        self.change_library()
        self.library.by_type("IfcMaterial")[0].Category = "concrete-v2"

        self.update()

        assert len(self.file.by_type("IfcMaterial")) == 1
        assert ifcopenshell.util.element.get_material(other_type).Category == "concrete-v2"

    def test_keeping_project_material_definitions(self):
        self.setup_library()
        self.change_library()
        self.library.by_type("IfcMaterial")[0].Category = "concrete-v2"

        new = self.update(materials="PROJECT")

        assert [m.Category for m in self.file.by_type("IfcMaterial")] == ["concrete"]
        assert ifcopenshell.util.element.get_materials(new)[0].Category == "concrete"

    def test_other_relationships_move_to_the_updated_type(self):
        self.setup_library()
        group = ifcopenshell.api.group.add_group(self.file, name="Group")
        ifcopenshell.api.group.assign_group(self.file, products=[self.project_type], group=group)
        self.change_library()

        new = self.update()

        assert new in group.IsGroupedBy[0].RelatedObjects

    def test_library_classifications_replace_project_ones(self):
        self.setup_library()
        classification = ifcopenshell.api.classification.add_classification(self.file, classification="Project")
        ifcopenshell.api.classification.add_reference(
            self.file, products=[self.project_type], classification=classification, identification="P1"
        )
        self.change_library()

        new = self.update()

        assert not [r for r in new.HasAssociations if r.is_a("IfcRelAssociatesClassification")]

    def test_keeping_project_only_classifications(self):
        self.setup_library()
        classification = ifcopenshell.api.classification.add_classification(self.file, classification="Project")
        ifcopenshell.api.classification.add_reference(
            self.file, products=[self.project_type], classification=classification, identification="P1"
        )
        self.change_library()

        new = self.update(keep_project_classifications=True)

        rels = [r for r in new.HasAssociations if r.is_a("IfcRelAssociatesClassification")]
        assert [r.RelatingClassification.Identification for r in rels] == ["P1"]

    def test_an_element_missing_from_the_project_is_rejected(self):
        self.setup_library()
        other = ifcopenshell.api.root.create_entity(self.library, ifc_class="IfcWallType")

        with pytest.raises(ValueError):
            ifcopenshell.api.project.update_asset(self.file, library=self.library, element=other)

    def test_a_class_change_is_rejected(self):
        self.setup_library()
        global_id = self.library_type.GlobalId
        self.library = ifcopenshell.api.project.create_file(version=self.file.schema)
        slab_type = ifcopenshell.api.root.create_entity(self.library, ifc_class="IfcSlabType")
        slab_type.GlobalId = global_id

        with pytest.raises(ValueError):
            ifcopenshell.api.project.update_asset(self.file, library=self.library, element=slab_type)


class TestUpdateAssetGeometry(test.bootstrap.IFC4):
    def make_furniture_type(self, library, height):
        body = add_body_context(library)
        furniture_type = ifcopenshell.api.root.create_entity(library, ifc_class="IfcFurnitureType", name="Desk")
        representation = ifcopenshell.api.geometry.add_wall_representation(
            library, context=body, length=1.0, height=height, thickness=0.5
        )
        ifcopenshell.api.geometry.assign_representation(library, product=furniture_type, representation=representation)
        style = ifcopenshell.api.style.add_style(library, name="Oak")
        ifcopenshell.api.style.add_surface_style(
            library,
            style=style,
            ifc_class="IfcSurfaceStyleShading",
            attributes={"SurfaceColour": {"Name": None, "Red": 0.5, "Green": 0.3, "Blue": 0.1}},
        )
        ifcopenshell.api.style.assign_representation_styles(
            library, shape_representation=representation, styles=[style]
        )
        return furniture_type

    def setup_project(self):
        ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(self.file)
        add_body_context(self.file)
        self.library = self.make_library(height=0.7)
        self.project_type = ifcopenshell.api.project.append_asset(
            self.file, library=self.library, element=self.library_type
        )
        self.desk = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcFurniture")
        ifcopenshell.api.type.assign_type(self.file, related_objects=[self.desk], relating_type=self.project_type)

    def make_library(self, height):
        global_id = getattr(self, "library_type", None) and self.library_type.GlobalId
        library = ifcopenshell.api.project.create_file(version=self.file.schema)
        ifcopenshell.api.root.create_entity(library, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(library)
        self.library_type = self.make_furniture_type(library, height)
        if global_id:
            self.library_type.GlobalId = global_id
        return library

    def get_height(self, representation_map) -> float:
        """Height of the desk in metres; the project and library use millimetres."""
        item = representation_map.MappedRepresentation.Items[0]
        return round(item.Depth / 1000, 6)

    def test_library_geometry_is_mapped_into_occurrences(self):
        self.setup_project()
        self.library = self.make_library(height=0.9)

        new = ifcopenshell.api.project.update_asset(self.file, library=self.library, element=self.library_type)

        assert [self.get_height(m) for m in new.RepresentationMaps] == [0.9]
        mapped_item = self.desk.Representation.Representations[0].Items[0]
        assert mapped_item.MappingSource == new.RepresentationMaps[0]
        assert len(self.file.by_type("IfcRepresentationMap")) == 1

    def test_keeping_project_geometry(self):
        self.setup_project()
        self.library = self.make_library(height=0.9)

        new = ifcopenshell.api.project.update_asset(
            self.file, library=self.library, element=self.library_type, geometry="PROJECT"
        )

        assert [self.get_height(m) for m in new.RepresentationMaps] == [0.7]
        assert self.desk.Representation.Representations[0].Items[0].MappingSource == new.RepresentationMaps[0]
        assert len(self.file.by_type("IfcRepresentationMap")) == 1

    def test_library_styles_replace_same_named_project_ones_everywhere(self):
        self.setup_project()
        self.library = self.make_library(height=0.7)
        shading = self.library.by_type("IfcSurfaceStyleShading")[0]
        shading.SurfaceColour.Red = 0.9

        ifcopenshell.api.project.update_asset(self.file, library=self.library, element=self.library_type)

        assert [s.Name for s in self.file.by_type("IfcSurfaceStyle")] == ["Oak"]
        assert self.file.by_type("IfcSurfaceStyleShading")[0].SurfaceColour.Red == 0.9

    def test_keeping_project_styles(self):
        self.setup_project()
        self.library = self.make_library(height=0.7)
        self.library.by_type("IfcSurfaceStyleShading")[0].SurfaceColour.Red = 0.9

        ifcopenshell.api.project.update_asset(
            self.file, library=self.library, element=self.library_type, styles="PROJECT"
        )

        assert [s.Name for s in self.file.by_type("IfcSurfaceStyle")] == ["Oak"]
        assert self.file.by_type("IfcSurfaceStyleShading")[0].SurfaceColour.Red == 0.5
