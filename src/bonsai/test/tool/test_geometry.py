# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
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

from typing import Union

import bpy
import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.profile
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.util.representation
import numpy as np
import pytest
from ifcopenshell.util.shape_builder import ShapeBuilder
from mathutils import Matrix

import bonsai.core.tool
import bonsai.tool as tool
from bonsai.bim.module.model.data import ItemData
from bonsai.tool.geometry import Geometry as subject
from test.bim.bootstrap import NewFile, NewIfc


class TestImplementsTool(NewFile):
    def test_run(self):
        assert isinstance(subject(), bonsai.core.tool.Geometry)


class TestUpdateItemAttributes(NewIfc):
    @pytest.mark.parametrize("shared", [False, True])
    def test_replacing_unnamed_profile_preserves_other_users(self, shared):
        ifc = tool.Ifc.get()
        model_context = ifcopenshell.util.representation.get_context(ifc, "Model")
        body = ifcopenshell.api.context.add_context(
            ifc, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model_context
        )
        old_profile = ifcopenshell.api.profile.add_parameterized_profile(ifc, ifc_class="IfcRectangleProfileDef")
        old_profile.XDim, old_profile.YDim = 0.2, 0.3
        old_id = old_profile.id()
        new_profile = ifcopenshell.api.profile.add_parameterized_profile(ifc, ifc_class="IfcRectangleProfileDef")
        new_profile.ProfileName, new_profile.XDim, new_profile.YDim = "New section", 0.4, 0.5
        material_profile = None
        if shared:
            profile_set = ifcopenshell.api.material.add_material_set(ifc, set_type="IfcMaterialProfileSet")
            material = ifcopenshell.api.material.add_material(ifc, name="Steel")
            material_profile = ifcopenshell.api.material.add_profile(
                ifc, profile_set=profile_set, material=material, profile=old_profile
            )
        representation = ifcopenshell.api.geometry.add_profile_representation(
            ifc, context=body, profile=old_profile, depth=3
        )
        source_obj = bpy.data.objects.new("Beam", bpy.data.meshes.new("Beam"))
        bpy.context.scene.collection.objects.link(source_obj)
        tool.Geometry.link(representation, source_obj.data)
        tool.Geometry.get_geometry_props().representation_obj = source_obj
        ItemData.is_loaded = False
        item = representation.Items[0]
        item_obj = bpy.data.objects.new("Extrusion", bpy.data.meshes.new("Extrusion"))
        bpy.context.scene.collection.objects.link(item_obj)
        tool.Geometry.link(item, item_obj.data)
        tool.Geometry.get_mesh_props(item_obj.data).item_profile = str(new_profile.id())

        subject.update_item_attributes(item_obj)
        assert item.SweptArea == new_profile
        if shared:
            assert tool.Ifc.get_entity_by_id(old_id) == old_profile
            assert material_profile.Profile == old_profile
        else:
            assert tool.Ifc.get_entity_by_id(old_id) is None


class TestChangeObjectData(NewFile):
    def test_change_single_object_data(self):
        data1 = bpy.data.meshes.new("Mesh")
        data2 = bpy.data.meshes.new("Mesh")
        obj1 = bpy.data.objects.new("Object", data1)
        obj2 = bpy.data.objects.new("Object", data1)
        subject.change_object_data(obj1, data2, is_global=False)
        assert obj1.data == data2
        assert obj2.data == data1

    def test_change_object_data_globally(self):
        data1 = bpy.data.meshes.new("Mesh")
        data2 = bpy.data.meshes.new("Mesh")
        obj1 = bpy.data.objects.new("Object", data1)
        obj2 = bpy.data.objects.new("Object", data1)
        subject.change_object_data(obj1, data2, is_global=True)
        assert obj1.data == data2
        assert obj2.data == data2


class TestClearCache(NewFile):
    def test_nothing(self):
        pass  # TODO I don't know how to test this


class TestClearModifiers(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        obj.modifiers.new("IfcOpeningElement", "BOOLEAN")
        subject.clear_modifiers(obj)
        assert len(obj.modifiers) == 0


class TestClearScale(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        obj.scale[0] = 2
        subject.clear_scale(obj)
        assert list(obj.scale) == [1, 1, 1]


class TestDeleteData(NewFile):
    def test_run(self):
        data = bpy.data.meshes.new("Mesh")
        subject.delete_data(data)
        assert not bpy.data.meshes.get("Mesh")


class TestDoesRepresentationIdExist(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        representation = ifc.createIfcShapeRepresentation()
        assert subject.does_representation_id_exist(representation.id()) is True
        assert subject.does_representation_id_exist(12345) is False


class TestDuplicateObjectData(NewFile):
    def test_run(self):
        data = bpy.data.meshes.new("Mesh")
        obj = bpy.data.objects.new("Object", data)
        new_data = subject.duplicate_object_data(obj)
        assert obj.data == data
        assert isinstance(new_data, bpy.types.Mesh)


class TestGetObjectData(NewFile):
    def test_run(self):
        data = bpy.data.meshes.new("Mesh")
        obj = bpy.data.objects.new("Object", data)
        assert subject.get_object_data(obj) == obj.data


class TestGetObjectMaterialsWithoutStyles(NewFile):
    def test_run(self):
        material1 = bpy.data.materials.new("Material")
        material2 = bpy.data.materials.new("Material")
        material3 = bpy.data.materials.new("Material")
        props = tool.Style.get_material_style_props(material3)
        props.ifc_definition_id = 1
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        obj.data.materials.append(material1)
        obj.data.materials.append(material2)
        obj.data.materials.append(material3)
        assert subject.get_object_materials_without_styles(obj) == [material1, material2]


class TestGetRepresentationData(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        context = ifc.createIfcGeometricRepresentationContext()
        representation = ifc.createIfcShapeRepresentation()
        representation.ContextOfItems = context
        data = bpy.data.meshes.new("1/2")
        assert subject.get_representation_data(representation) == data


class TestGetActiveRepresentation(NewFile):
    def test_returns_representation_for_live_id(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        representation = ifc.createIfcShapeRepresentation()
        mesh = bpy.data.meshes.new("Mesh")
        obj = bpy.data.objects.new("Object", mesh)
        tool.Geometry.get_mesh_props(mesh).ifc_definition_id = representation.id()
        assert subject.get_active_representation(obj) == representation

    def test_returns_none_when_mesh_has_no_id(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        assert subject.get_active_representation(obj) is None

    def test_returns_none_when_id_is_stale(self):
        """A representation rebuild can free the old entity while obj.data
        still tracks its id. Returning ``None`` keeps every UI redraw alive
        instead of spamming ``RuntimeError`` from the by_id lookup."""
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        representation = ifc.createIfcShapeRepresentation()
        mesh = bpy.data.meshes.new("Mesh")
        obj = bpy.data.objects.new("Object", mesh)
        stale_id = representation.id()
        tool.Geometry.get_mesh_props(mesh).ifc_definition_id = stale_id
        ifc.remove(representation)
        assert subject.get_active_representation(obj) is None


class TestGetRepresentationId(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        representation = ifc.createIfcShapeRepresentation()
        assert subject.get_representation_id(representation) == representation.id()


class TestGetRepresentationName(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        context = ifc.createIfcGeometricRepresentationContext()
        representation = ifc.createIfcShapeRepresentation()
        representation.ContextOfItems = context
        assert subject.get_representation_name(representation) == f"{context.id()}/{representation.id()}"


class TestGetStyles(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        style = ifc.createIfcSurfaceStyle()
        material = bpy.data.materials.new("Material")
        tool.Ifc.link(style, material)
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        obj.data.materials.append(material)
        assert subject.get_styles(obj) == [style]


class TestGetTextLiteral(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        item = ifc.createIfcTextLiteralWithExtent()
        representation = ifc.createIfcShapeRepresentation(Items=[item])
        assert subject.get_text_literal(representation) == item


class TestGetCartesianPointCoordinateOffset(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        oprops = tool.Blender.get_object_bim_props(obj)
        oprops.blender_offset_type = "CARTESIAN_POINT"
        props = tool.Georeference.get_georeference_props()
        props.has_blender_offset = True
        oprops.cartesian_point_offset = "1,2,3"
        assert np.allclose(subject.get_cartesian_point_offset(obj), np.array((1.0, 2.0, 3.0)))

    def test_get_null_if_not_a_cartesian_point_offset_type(self):
        obj = bpy.data.objects.new("Object", None)
        props = tool.Georeference.get_georeference_props()
        props.has_blender_offset = True
        oprops = tool.Blender.get_object_bim_props(obj)
        oprops.cartesian_point_offset = "1,2,3"
        assert subject.get_cartesian_point_offset(obj) is None

    def test_get_null_if_no_blender_offset(self):
        obj = bpy.data.objects.new("Object", None)
        oprops = tool.Blender.get_object_bim_props(obj)
        oprops.blender_offset_type = "CARTESIAN_POINT"
        props = tool.Georeference.get_georeference_props()
        props.has_blender_offset = False
        assert subject.get_cartesian_point_offset(obj) is None


class TestGetTrueMatrixWorld(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        obj.matrix_world = Matrix.Rotation(np.pi / 2, 4, "Z") @ Matrix.Translation((1.0, 2.0, 3.0))
        assert np.allclose(subject.get_true_matrix_world(obj), np.array(obj.matrix_world))

    def test_undoing_a_cartesian_point_offset_along_the_objects_axes(self):
        # A mesh stored relative to (1000, 2000, 30) sits at the placement translated by that
        # offset along the object's own axes, here rotated 90 degrees about Z.
        obj = bpy.data.objects.new("Object", None)
        obj.matrix_world = Matrix.Rotation(np.pi / 2, 4, "Z") @ Matrix.Translation((1000.0, 2000.0, 30.0))
        oprops = tool.Blender.get_object_bim_props(obj)
        oprops.blender_offset_type = "CARTESIAN_POINT"
        oprops.cartesian_point_offset = "1000,2000,30"
        # Blender holds the matrix in float32, so the fold is only precise to that.
        assert np.allclose(subject.get_true_matrix_world(obj), np.array(Matrix.Rotation(np.pi / 2, 4, "Z")), atol=1e-3)


class TestGetElementType(NewFile):
    def test_run(self):
        bpy.ops.bim.create_project()
        ifc = tool.Ifc.get()
        element = ifc.createIfcWall()
        type = ifc.createIfcWallType()
        ifcopenshell.api.type.assign_type(ifc, related_objects=[element], relating_type=type)
        assert subject.get_element_type(element) == type


class TestGetElementsOfType(NewFile):
    def test_run(self):
        bpy.ops.bim.create_project()
        ifc = tool.Ifc.get()
        element = ifc.createIfcWall()
        type = ifc.createIfcWallType()
        ifcopenshell.api.type.assign_type(ifc, related_objects=[element], relating_type=type)
        assert subject.get_elements_of_type(type) == (element,)


class TestGetTotalRepresentationItems(NewFile):
    def test_run(self):
        material1 = bpy.data.materials.new("Material")
        material2 = bpy.data.materials.new("Material")
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        obj.data.materials.append(material1)
        obj.data.materials.append(material2)
        assert subject.get_total_representation_items(obj) == 2


class TestHasDataUsers(NewFile):
    def test_run(self):
        data = bpy.data.meshes.new("Mesh")
        assert subject.has_data_users(data) is False
        bpy.data.objects.new("Object", data)
        assert subject.has_data_users(data) is True


class TestImportRepresentationParameters(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        swept_area = ifc.createIfcCircleProfileDef(Radius=1)
        item = ifc.createIfcExtrudedAreaSolid(SweptArea=swept_area, Depth=2)
        representation = ifc.createIfcShapeRepresentation(Items=[item])
        data = bpy.data.meshes.new("Mesh")
        mprops = tool.Geometry.get_mesh_props(data)
        mprops.ifc_definition_id = representation.id()
        subject.import_representation_parameters(data)
        assert mprops.ifc_parameters[0].name == "IfcExtrudedAreaSolid/Depth"
        assert mprops.ifc_parameters[0].step_id == item.id()
        assert mprops.ifc_parameters[0].index == 3
        assert mprops.ifc_parameters[1].name == "IfcCircleProfileDef/Radius"
        assert mprops.ifc_parameters[1].step_id == swept_area.id()
        assert mprops.ifc_parameters[1].index == 3


class TestImportItem(NewFile):
    FAR = np.array([1000.0, 2000.0, 30.0])
    CUBE = np.array([[x, y, z] for z in (0.0, 1.0) for y in (0.0, 1.0) for x in (0.0, 1.0)])
    CUBE_FACES = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]

    def create_file(self):
        ifc = ifcopenshell.api.project.create_file(version="IFC4")
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(ifc, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(ifc, context_type="Model")
        ifcopenshell.api.context.add_context(
            ifc, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        tool.Ifc.set(ifc)
        tool.Loader.load_settings()
        return ifc

    def import_item(self, item, element_matrix, element_offset=None):
        element_obj = bpy.data.objects.new("Element", bpy.data.meshes.new("Element"))
        element_obj.matrix_world = Matrix(element_matrix.tolist())
        if element_offset is not None:
            oprops = tool.Blender.get_object_bim_props(element_obj)
            oprops.blender_offset_type = "CARTESIAN_POINT"
            oprops.cartesian_point_offset = ",".join(map(str, element_offset))
        subject.get_geometry_props().representation_obj = element_obj
        obj = bpy.data.objects.new("Item", bpy.data.meshes.new("Item"))
        tool.Ifc.link(item, obj.data)
        obj.matrix_world = element_obj.matrix_world
        subject.import_item(obj)
        return obj

    def world_vertices(self, obj):
        return sorted(np.round([obj.matrix_world @ v.co for v in obj.data.vertices], 3).tolist())

    def test_items_land_where_the_element_is(self):
        builder = ShapeBuilder(self.create_file())
        rotation = np.array(Matrix.Rotation(np.pi / 2, 4, "Z"))
        # The element's mesh is stored relative to FAR, so its object sits at the placement
        # translated by FAR along its own axes.
        element_matrix = rotation @ np.array(Matrix.Translation(self.FAR))

        solid = builder.extrude(builder.rectangle(size=(1.0, 1.0)), magnitude=1.0, position=self.FAR)
        obj = self.import_item(solid, element_matrix, self.FAR)
        expected = (self.CUBE + self.FAR) @ rotation[:3, :3].T
        assert self.world_vertices(obj) == sorted(np.round(expected, 3).tolist())

        plane = builder.plane(location=self.FAR + (0.5, 0.0, 0.0), normal=(1.0, 0.0, 0.0))
        obj = self.import_item(builder.half_space_solid(plane), element_matrix, self.FAR)
        expected = rotation[:3, :3] @ (self.FAR + (0.5, 0.0, 0.0))
        assert np.allclose(obj.matrix_world.translation, expected, atol=1e-3)

    def test_a_far_item_gets_its_own_offset(self):
        builder = ShapeBuilder(self.create_file())
        obj = self.import_item(builder.mesh(self.CUBE + self.FAR, self.CUBE_FACES), np.eye(4))
        assert subject.get_cartesian_point_offset(obj) is not None
        assert np.abs([v.co[:] for v in obj.data.vertices]).max() < tool.Loader.settings.distance_limit
        assert self.world_vertices(obj) == sorted(np.round(self.CUBE + self.FAR, 3).tolist())


class StructuralFaceFile(NewFile):
    def create_file(self):
        ifc = ifcopenshell.api.project.create_file(version="IFC4")
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(ifc)  # millimetres
        model = ifcopenshell.api.context.add_context(ifc, context_type="Model")
        graph = ifcopenshell.api.context.add_context(
            ifc, context_type="Model", context_identifier="Reference", target_view="GRAPH_VIEW", parent=model
        )
        body = ifcopenshell.api.context.add_context(
            ifc, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        tool.Ifc.set(ifc)
        return ifc, graph, body

    def create_object(self, vertices, faces):
        mesh = bpy.data.meshes.new("Face")
        mesh.from_pydata(vertices, [], faces)
        return bpy.data.objects.new("Face", mesh)


class TestIsStructuralFaceMesh(StructuralFaceFile):
    def test_a_mesh_with_polygons_in_the_graph_view(self):
        ifc, graph, body = self.create_file()
        obj = self.create_object([(0, 0, 0), (1, 0, 0), (1, 1, 0)], [(0, 1, 2)])
        assert subject.is_structural_face_mesh(obj, graph)
        assert not subject.is_structural_face_mesh(obj, body)

    def test_a_mesh_without_polygons(self):
        ifc, graph, body = self.create_file()
        obj = self.create_object([(0, 0, 0), (1, 0, 0)], [])
        assert not subject.is_structural_face_mesh(obj, graph)


class TestAddStructuralFaceRepresentation(StructuralFaceFile):
    SQUARE = [(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)]
    HOLE = [(0.5, 0.5, 0), (1.5, 0.5, 0), (1.5, 1.5, 0), (0.5, 1.5, 0)]
    # A square with a square hole, as four quads around the hole
    FACES = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    def test_a_face_with_a_hole_in_project_units(self):
        ifc, graph, body = self.create_file()
        obj = self.create_object(self.SQUARE + self.HOLE, self.FACES)
        representation = subject.add_structural_face_representation(obj, graph)
        assert representation.is_a("IfcTopologyRepresentation")
        assert representation.RepresentationType == "Face"
        face = representation.Items[0]
        assert face.is_a("IfcFaceSurface")
        assert len(face.Bounds) == 2
        points = sorted(
            tuple(e.EdgeElement.EdgeStart.VertexGeometry.Coordinates) for e in face.Bounds[0].Bound.EdgeList
        )
        assert points == [(0.0, 0.0, 0.0), (0.0, 2000.0, 0.0), (2000.0, 0.0, 0.0), (2000.0, 2000.0, 0.0)]

    def test_the_axes_of_the_face_it_replaces_are_kept(self):
        ifc, graph, body = self.create_file()
        element = ifc.createIfcStructuralSurfaceMember(GlobalId=ifcopenshell.guid.new())
        builder = ShapeBuilder(ifc)
        old = builder.face_surface(
            [(0, 0, 0), (1000, 0, 0), (1000, 1000, 0), (0, 1000, 0)], normal=(0, 0, -1), x_axis=(0, 1, 0)
        )
        ifcopenshell.api.geometry.assign_representation(
            ifc, product=element, representation=builder.get_representation(graph, [old])
        )
        obj = self.create_object(self.SQUARE, [(0, 1, 2, 3)])
        tool.Ifc.link(element, obj)
        face = subject.add_structural_face_representation(obj, graph).Items[0]
        assert np.allclose(face.FaceSurface.Position.Axis.DirectionRatios, (0, 0, -1))
        assert np.allclose(face.FaceSurface.Position.RefDirection.DirectionRatios, (0, 1, 0))

    def test_a_mesh_out_of_one_plane_is_refused(self):
        ifc, graph, body = self.create_file()
        obj = self.create_object([(0, 0, 0), (2, 0, 0), (2, 2, 1), (0, 2, 0)], [(0, 1, 2), (0, 2, 3)])
        assert subject.add_structural_face_representation(obj, graph) is None


class TestIsBodyRepresentation(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        context = ifc.createIfcGeometricRepresentationContext()
        representation = ifc.createIfcShapeRepresentation()
        representation.ContextOfItems = context
        context.ContextIdentifier = "Body"
        assert subject.is_body_representation(representation) is True
        context.ContextIdentifier = "Clearance"
        assert subject.is_body_representation(representation) is False


class TestIsBoxRepresentation(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        context = ifc.createIfcGeometricRepresentationContext()
        representation = ifc.createIfcShapeRepresentation()
        representation.ContextOfItems = context
        context.ContextIdentifier = "Box"
        assert subject.is_box_representation(representation) is True
        context.ContextIdentifier = "Clearance"
        assert subject.is_box_representation(representation) is False


class TestIsMappedRepresentation(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        representation = ifc.createIfcShapeRepresentation()
        assert subject.is_mapped_representation(representation) is False
        representation.RepresentationType = "MappedRepresentation"
        assert subject.is_mapped_representation(representation) is True


class TestIsTypeProduct(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        assert subject.is_type_product(ifc.createIfcWall()) is False
        assert subject.is_type_product(ifc.createIfcWallType()) is True


class TestLink(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        element = ifc.createIfcShapeRepresentation()
        obj = bpy.data.meshes.new("Mesh")
        subject.link(element, obj)
        assert tool.Geometry.get_mesh_props(obj).ifc_definition_id == element.id()


class TestRecordObjectMaterials(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        style = ifc.createIfcSurfaceStyle()
        material = bpy.data.materials.new("Material")
        tool.Ifc.link(style, material)
        obj.data.materials.append(material)
        subject.record_object_materials(obj)
        assert tool.Geometry.get_mesh_props(obj.data).material_checksum == str([style.id()])


class TestRecordObjectPosition(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        props = tool.Blender.get_object_bim_props(obj)
        subject.record_object_position(obj)
        assert props.location_checksum == repr(tool.Blender.np_array_legacy(obj.matrix_world.translation).tobytes())
        assert props.rotation_checksum == repr(tool.Blender.np_array_legacy(obj.matrix_world.to_3x3()).tobytes())


class TestReimportElementRepresentations(NewFile):
    def test_give_an_empty_its_first_mesh(self):
        ifc = ifcopenshell.api.project.create_file(version="IFC4")
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(ifc, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(ifc, context_type="Model")
        body = ifcopenshell.api.context.add_context(
            ifc, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        tool.Ifc.set(ifc)
        element = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcSlab")
        obj = bpy.data.objects.new("Slab", None)
        # A hidden collection, like IfcTypeProduct: removing the old object leaves a stale view layer base.
        collection = bpy.data.collections.new("Hidden")
        bpy.context.scene.collection.children.link(collection)
        collection.objects.link(obj)
        bpy.context.view_layer.layer_collection.children[collection.name].hide_viewport = True
        tool.Ifc.link(element, obj)
        representation = ifcopenshell.api.geometry.add_slab_representation(ifc, context=body, depth=0.2)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)

        subject.reimport_element_representations(obj, representation)

        obj = tool.Ifc.get_object(element)
        assert isinstance(obj.data, bpy.types.Mesh)
        assert obj.data.vertices
        assert None not in list(bpy.context.view_layer.objects)


class TestRemoveConnection(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc().set(ifc)
        element1 = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcWall")
        element2 = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcWall")
        rel = ifcopenshell.api.geometry.connect_path(ifc, relating_element=element1, related_element=element2)
        subject.remove_connection(rel)
        assert not tool.Ifc.get().by_type("IfcRelConnectsPathElements")


class TestRenameObject(NewFile):
    def test_run(self):
        obj = bpy.data.meshes.new("Mesh")
        subject.rename_object(obj, "name")
        assert obj.name == "name"


class TestReplaceObjectWithEmpty(NewFile):
    def validate(
        self,
        element: ifcopenshell.entity_instance,
        obj: bpy.types.Object,
        new_obj: bpy.types.Object,
        new_data: Union[bpy.types.Mesh, None],
    ) -> None:
        assert not tool.Blender.is_valid_data_block(obj)
        assert new_obj.users_collection[0] == bpy.context.scene.collection
        assert tool.Ifc.get_entity(new_obj) == element
        assert tool.Ifc.get_object(element) == new_obj
        assert new_obj.data is new_data
        assert new_obj.matrix_world.translation.x == 1

    def create_object(
        self, name: str, data: Union[bpy.types.Mesh, None], ifc_class: str
    ) -> tuple[bpy.types.Object, ifcopenshell.entity_instance]:
        ifc = tool.Ifc.get()
        obj = bpy.data.objects.new(name, data)
        obj.matrix_world.translation.x = 1
        bpy.context.scene.collection.objects.link(obj)
        element = ifc.create_entity(ifc_class)
        tool.Ifc.link(element, obj)
        return obj, element

    def run_test_replace_non_global(
        self, from_data: Union[bpy.types.Mesh, None], to_data: Union[bpy.types.Mesh, None]
    ) -> None:
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        obj, element = self.create_object("Object", from_data, "IfcWall")
        new_obj = subject.recreate_object_with_data(obj, to_data)
        if from_data:
            assert tool.Blender.is_valid_data_block(from_data)
        self.validate(element, obj, new_obj, to_data)

    def test_replace_mesh_with_empty(self) -> None:
        self.run_test_replace_non_global(bpy.data.meshes.new("Mesh"), None)

    def test_replace_empty_with_mesh(self) -> None:
        self.run_test_replace_non_global(None, bpy.data.meshes.new("New Mesh"))

    def run_test_for_global_argument(
        self, from_data: Union[bpy.types.Mesh, None], to_data: Union[bpy.types.Mesh, None]
    ) -> None:
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        type_obj, element_type = self.create_object("IfcWallType", from_data, "IfcWallType")
        obj1, element1 = self.create_object("IfcWall1", from_data, "IfcWall")
        obj2, element2 = self.create_object("IfcWall2", from_data, "IfcWall")
        ifcopenshell.api.type.assign_type(ifc, related_objects=[element1, element2], relating_type=element_type)

        to_data = to_data
        new_obj = subject.recreate_object_with_data(type_obj, to_data, is_global=True)
        if from_data:
            assert tool.Blender.is_valid_data_block(from_data)

        self.validate(element_type, type_obj, new_obj, to_data)
        self.validate(element1, obj1, bpy.data.objects["IfcWall1"], to_data)
        self.validate(element2, obj2, bpy.data.objects["IfcWall2"], to_data)

    def test_replace_mesh_with_empty_global(self) -> None:
        self.run_test_for_global_argument(bpy.data.meshes.new("Mesh"), None)

    def test_replace_empty_with_mesh_global(self) -> None:
        self.run_test_for_global_argument(None, bpy.data.meshes.new("New Mesh"))


class TestResolveMappedRepresentation(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        mapped_representation = ifc.createIfcShapeRepresentation()
        representation = ifc.createIfcShapeRepresentation()
        mapped_representation.RepresentationType = "MappedRepresentation"
        mapped_representation.Items = [
            ifc.createIfcMappedItem(MappingSource=ifc.createIfcRepresentationMap(MappedRepresentation=representation))
        ]
        assert subject.resolve_mapped_representation(mapped_representation) == representation

    def test_return_a_representation_if_not_mapped(self):
        ifc = ifcopenshell.file()
        representation = ifc.createIfcShapeRepresentation()
        assert subject.resolve_mapped_representation(representation) == representation


class TestRunGeometryUpdateRepresentation(NewFile):
    def test_nothing(self):
        pass


class TestRunStyleAddStyle(NewFile):
    def test_nothing(self):
        pass


class TestSelectConnection(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc().set(ifc)

        element1 = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcWall")
        obj1 = bpy.data.objects.new("Object", None)
        bpy.context.scene.collection.objects.link(obj1)
        tool.Ifc.link(element1, obj1)

        element2 = ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcWall")
        obj2 = bpy.data.objects.new("Object", None)
        bpy.context.scene.collection.objects.link(obj2)
        tool.Ifc.link(element2, obj2)

        rel = ifcopenshell.api.geometry.connect_path(ifc, relating_element=element1, related_element=element2)

        subject.select_connection(rel)
        assert obj1 in bpy.context.selected_objects
        assert obj2 in bpy.context.selected_objects


class TestShouldForceFacetedBrep(NewFile):
    def test_run(self):
        result = tool.Geometry.get_geometry_props().should_force_faceted_brep
        assert subject.should_force_faceted_brep() is result


class TestShouldForceTriangulation(NewFile):
    def test_run(self):
        result = tool.Geometry.get_geometry_props().should_force_triangulation
        assert subject.should_force_triangulation() is result


class TestShouldGenerateUVs(NewFile):
    def test_needs_mesh_data(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        assert subject.should_generate_uvs(obj) is False

    def test_needs_nodes(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        material = bpy.data.materials.new("Material")
        obj.data.materials.append(material)
        tool.Style.set_use_nodes(material, False)
        assert subject.should_generate_uvs(obj) is False

    def test_needs_texture_coordinates_with_a_uv_output(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        material = bpy.data.materials.new("Material")
        obj.data.materials.append(material)
        tool.Style.set_use_nodes(material, True)

        bsdf = tool.Blender.get_material_node(material, "BSDF_PRINCIPLED")
        node = material.node_tree.nodes.new(type="ShaderNodeTexImage")
        material.node_tree.links.new(bsdf.inputs["Base Color"], node.outputs["Color"])

        coords = material.node_tree.nodes.new(type="ShaderNodeTexCoord")
        material.node_tree.links.new(node.inputs["Vector"], coords.outputs["UV"])
        assert subject.should_generate_uvs(obj) is True

    def test_accepts_a_uv_map_node(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        material = bpy.data.materials.new("Material")
        obj.data.materials.append(material)
        tool.Style.set_use_nodes(material, True)

        bsdf = tool.Blender.get_material_node(material, "BSDF_PRINCIPLED")
        node = material.node_tree.nodes.new(type="ShaderNodeTexImage")
        material.node_tree.links.new(bsdf.inputs["Base Color"], node.outputs["Color"])

        coords = material.node_tree.nodes.new(type="ShaderNodeUVMap")
        coords.uv_map = "UVMap"
        material.node_tree.links.new(node.inputs["Vector"], coords.outputs["UV"])
        assert subject.should_generate_uvs(obj) is True


class TestShouldUsePresentationStyleAssignment(NewFile):
    def test_run(self):
        result = tool.Geometry.get_geometry_props().should_use_presentation_style_assignment
        assert subject.should_use_presentation_style_assignment() is result


class TestGetProfileSetUsage(NewFile):
    def test_getting_a_profile_set_usage(self):
        ifc = ifcopenshell.file()
        element = ifc.createIfcColumn()
        assert subject.get_profile_set_usage(element) is None
        usage = ifc.createIfcMaterialProfileSetUsage()
        ifc.createIfcRelAssociatesMaterial(RelatingMaterial=usage, RelatedObjects=[element])
        assert subject.get_profile_set_usage(element) == usage


class TestGetIfcRepresentationClass(NewFile):
    def test_detecting_profile_set_representations(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcColumn()
        ifc.createIfcRelAssociatesMaterial(
            RelatingMaterial=ifc.createIfcMaterialProfileSetUsage(), RelatedObjects=[element]
        )
        representation = ifc.createIfcShapeRepresentation()
        assert (
            subject.get_ifc_representation_class(element, representation)
            == "IfcExtrudedAreaSolid/IfcMaterialProfileSetUsage"
        )

    def test_detecting_rectangular_extrusions(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcColumn()
        representation = ifc.createIfcShapeRepresentation(
            Items=[ifc.createIfcExtrudedAreaSolid(SweptArea=ifc.createIfcRectangleProfileDef())]
        )
        assert (
            subject.get_ifc_representation_class(element, representation)
            == "IfcExtrudedAreaSolid/IfcRectangleProfileDef"
        )

    def test_detecting_circle_extrusions(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcColumn()
        representation = ifc.createIfcShapeRepresentation(
            Items=[ifc.createIfcExtrudedAreaSolid(SweptArea=ifc.createIfcCircleProfileDef())]
        )
        assert (
            subject.get_ifc_representation_class(element, representation) == "IfcExtrudedAreaSolid/IfcCircleProfileDef"
        )

    def test_detecting_text_representations(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcAnnotation()
        element.ObjectType = "TEXT"
        assert subject.get_ifc_representation_class(element, None) == "IfcTextLiteral"

    def test_detecting_text_and_geometric_representations(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcAnnotation()
        element.ObjectType = "TEXT_LEADER"
        assert subject.get_ifc_representation_class(element, None) == "IfcGeometricCurveSet/IfcTextLiteral"

    def test_returning_null_for_non_parametric_representations(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        assert subject.get_ifc_representation_class(ifc.createIfcColumn(), ifc.createIfcShapeRepresentation()) is None


class TestRemoveRepresentationItem(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcWall()

        items = [ifc.createIfcExtrudedAreaSolid(), ifc.createIfcExtrudedAreaSolid()]
        representation = ifc.createIfcShapeRepresentation(Items=items, ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)

        product_shape = element.Representation
        shape_aspect = subject.create_shape_aspect(product_shape, representation, items[:1], None)
        shape_aspect_id = shape_aspect.id()

        subject.remove_representation_item(items[0], element)
        assert tool.Ifc.get_entity_by_id(shape_aspect_id) is None
        assert set(representation.Items) == {items[1]}

    def test_remove_an_item_nested_in_a_geometric_set(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcAnnotation()
        points = [ifc.createIfcCartesianPoint((0.0, 0.0)), ifc.createIfcCartesianPoint((1.0, 0.0))]
        curves = [ifc.createIfcPolyline(points), ifc.createIfcPolyline(points)]
        curve_set = ifc.createIfcGeometricCurveSet(curves)
        other = ifc.createIfcGeometricCurveSet([ifc.createIfcPolyline(points)])
        representation = ifc.createIfcShapeRepresentation(Items=[curve_set, other], ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)
        curve_id = curves[0].id()
        curve_set_id = curve_set.id()

        subject.remove_representation_item(curves[0], element)
        assert tool.Ifc.get_entity_by_id(curve_id) is None
        assert curve_set.Elements == (curves[1],)

        subject.remove_representation_item(curves[1], element)
        assert tool.Ifc.get_entity_by_id(curve_set_id) is None
        assert representation.Items == (other,)

    def test_remove_an_item_nested_in_a_shell_based_surface_model(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcBuildingElementProxy()
        points = [ifc.createIfcCartesianPoint(p) for p in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))]
        shells = []
        for _ in range(2):
            face = ifc.createIfcFace([ifc.createIfcFaceOuterBound(ifc.createIfcPolyLoop(points), True)])
            shells.append(ifc.createIfcOpenShell([face]))
        model = ifc.createIfcShellBasedSurfaceModel(shells)
        other = ifc.createIfcShellBasedSurfaceModel([ifc.createIfcOpenShell([ifc.createIfcFace()])])
        representation = ifc.createIfcShapeRepresentation(Items=[model, other], ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)
        shell_id = shells[0].id()
        model_id = model.id()

        subject.remove_representation_item(shells[0], element)
        assert tool.Ifc.get_entity_by_id(shell_id) is None
        assert model.SbsmBoundary == (shells[1],)

        subject.remove_representation_item(shells[1], element)
        assert tool.Ifc.get_entity_by_id(model_id) is None
        assert representation.Items == (other,)

    def test_remove_an_item_nested_in_a_csg_solid(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcBuildingElementProxy()
        placement = ifc.createIfcAxis2Placement3D(ifc.createIfcCartesianPoint((0.0, 0.0, 0.0)))
        block = ifc.createIfcBlock(placement, 1.0, 1.0, 1.0)
        csg = ifc.createIfcCsgSolid(block)
        other = ifc.createIfcCsgSolid(ifc.createIfcBlock(placement, 2.0, 2.0, 2.0))
        representation = ifc.createIfcShapeRepresentation(Items=[csg, other], ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)
        csg_id = csg.id()

        subject.remove_representation_item(block, element)
        assert tool.Ifc.get_entity_by_id(csg_id) is None
        assert representation.Items == (other,)


class TestCreateShapeAspect(NewFile):
    def test_run(self):
        self.create_shape_aspect(use_element_type=False)
        self.create_shape_aspect(use_element_type=True)

    def create_shape_aspect(self, use_element_type):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcWallType() if use_element_type else ifc.createIfcWall()

        item = ifc.createIfcExtrudedAreaSolid()
        items = [item]
        representation = ifc.createIfcShapeRepresentation(Items=items, ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)

        product_shape = element.RepresentationMaps[0] if use_element_type else element.Representation
        subject.create_shape_aspect(product_shape, representation, items, None)
        assert len(product_shape.HasShapeAspects) == 1
        representation = product_shape.HasShapeAspects[0].ShapeRepresentations[0]
        assert set(representation.Items) == set(items)


class TestAddRepresentationItemToShapeAspect(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcWall()

        items = [ifc.createIfcExtrudedAreaSolid(), ifc.createIfcExtrudedAreaSolid()]
        representation = ifc.createIfcShapeRepresentation(Items=items, ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)
        product_shape = element.Representation
        shape_aspect0 = subject.create_shape_aspect(product_shape, representation, [items[0]], None)
        previous_shape_aspect_id = shape_aspect0.id()
        shape_aspect1 = subject.create_shape_aspect(product_shape, representation, [items[1]], None)

        subject.add_representation_item_to_shape_aspect([items[0]], shape_aspect1)
        # previous shape aspect removed as there won't be any items in it
        assert tool.Ifc.get_entity_by_id(previous_shape_aspect_id) is None
        representation = shape_aspect1.ShapeRepresentations[0]
        assert set(representation.Items) == set(items)


class TestRemoveRepresentationItemFromShapeAspect(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)

        context = ifc.createIfcGeometricRepresentationContext()
        element = ifc.createIfcWall()

        items = [ifc.createIfcExtrudedAreaSolid(), ifc.createIfcExtrudedAreaSolid()]
        representation = ifc.createIfcShapeRepresentation(Items=items, ContextOfItems=context)
        ifcopenshell.api.geometry.assign_representation(ifc, product=element, representation=representation)
        product_shape = element.Representation
        shape_aspect0 = subject.create_shape_aspect(product_shape, representation, [items[0]], None)
        previous_shape_aspect_id = shape_aspect0.id()
        previous_shape_aspect_rep_id = shape_aspect0.ShapeRepresentations[0].id()
        shape_aspect1 = subject.create_shape_aspect(product_shape, representation, [items[1]], None)

        subject.remove_representation_items_from_shape_aspect([items[0]], shape_aspect0)
        # previous shape aspect and representation are removed as there won't be any items in them
        assert tool.Ifc.get_entity_by_id(previous_shape_aspect_id) is None
        assert tool.Ifc.get_entity_by_id(previous_shape_aspect_rep_id) is None

        # items is removed from the representaiton
        subject.add_representation_item_to_shape_aspect([items[0]], shape_aspect1)
        subject.remove_representation_items_from_shape_aspect([items[1]], shape_aspect1)
        representation = shape_aspect1.ShapeRepresentations[0]
        assert set(representation.Items) == {items[0]}


class TestApplyItemIdsAsVertexGroups(NewFile):
    def test_run(self):
        bpy.ops.mesh.primitive_cube_add(size=10, location=(0, 0, 4))
        obj = bpy.data.objects["Cube"]
        bpy.ops.object.editmode_toggle()
        bpy.ops.mesh.quads_convert_to_tris()
        bpy.ops.mesh.duplicate_move()
        bpy.ops.object.editmode_toggle()

        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        assert len(mesh.polygons) == 24

        mesh["ios_edges"] = []  # Method requirement.
        ios_item_ids = (95,) * 12 + (45,) * 12
        mesh["ios_item_ids"] = ios_item_ids
        unique = tuple(dict.fromkeys(ios_item_ids))
        ios_item_ids_unique = [unique.index(i) for i in ios_item_ids]

        tool.Geometry.apply_item_ids_as_vertex_groups(obj)

        vertex_group_names = [vg.name for vg in obj.vertex_groups]
        assert vertex_group_names == [f"ios_item_id_{i}" for i in unique]

        verts = mesh.vertices
        for i, polygon in enumerate(mesh.polygons):
            for vi in polygon.vertices:
                vert = verts[vi]
                groups = [g.group for g in vert.groups]
                assert groups == [ios_item_ids_unique[i]]
