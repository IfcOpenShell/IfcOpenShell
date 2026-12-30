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

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import bpy
import ifcopenshell
import ifcopenshell.api.drawing
import ifcopenshell.api.group
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.guid
import ifcopenshell.util.element
import mathutils
import numpy as np
import pytest
from ifcopenshell.util.shape_builder import ShapeBuilder
from mathutils import Vector

import bonsai.core.drawing
import bonsai.core.tool
import bonsai.tool as tool
from bonsai.bim.module.drawing.data import DecoratorData
from bonsai.tool.drawing import Drawing as subject
from test.bim.bootstrap import NewFile


class TestImplementsTool(NewFile):
    def test_run(self):
        assert isinstance(subject(), bonsai.core.tool.Drawing)


class TestCopyRepresentation(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        source = ifc.createIfcAnnotation(Representation=ifc.createIfcProductDefinitionShape())
        dest = ifc.createIfcAnnotation()
        subject.copy_representation(source, dest)
        assert dest.Representation.is_a("IfcProductDefinitionShape")


class TestCreateAnnotationObject(NewFile):
    def test_nothing(self):
        pass


class TestCreateCamera(NewFile):
    def test_run(self):
        obj = subject.create_camera("Name", mathutils.Matrix(), "PERSPECTIVE", "PLAN_VIEW")
        assert obj.name == "Name"
        assert obj.matrix_world == mathutils.Matrix()
        assert isinstance(obj.data, bpy.types.Camera)
        assert obj.data.type == "PERSP"
        assert obj.data.ortho_scale == 50
        assert obj.data.clip_end == 10
        assert obj.users_collection == tuple()


class TestImportCameraProps(NewFile):
    def test_imports_perspective_camera_shifts_from_drawing_pset(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        pset = ifcopenshell.api.pset.add_pset(ifc, product=drawing, name="EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(
            ifc,
            pset=pset,
            properties={"PerspectiveShiftX": 0.125, "PerspectiveShiftY": -0.375},
        )
        camera = bpy.data.cameras.new("Camera")
        camera.type = "PERSP"

        subject.import_camera_props(drawing, camera)

        assert camera.shift_x == pytest.approx(0.125)
        assert camera.shift_y == pytest.approx(-0.375)

    def test_non_perspective_import_defaults_camera_shifts_to_zero(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        pset = ifcopenshell.api.pset.add_pset(ifc, product=drawing, name="EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(
            ifc,
            pset=pset,
            properties={"PerspectiveShiftX": 0.125, "PerspectiveShiftY": -0.375},
        )
        camera = bpy.data.cameras.new("Camera")
        camera.type = "ORTHO"
        camera.shift_x = 1.0
        camera.shift_y = -1.0

        subject.import_camera_props(drawing, camera)

        assert camera.shift_x == 0.0
        assert camera.shift_y == 0.0

    def test_defaults_edge_classification_props_when_pset_is_absent(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        camera = bpy.data.cameras.new("Camera")

        subject.import_camera_props(drawing, camera)

        props = subject.get_camera_props(camera)
        assert props.use_edge_classification is False
        assert props.render_creases is True
        assert props.valley_angle_min_degrees == pytest.approx(12.0)
        assert props.render_sharp is True
        assert props.ridge_angle_min_degrees == pytest.approx(45.0)
        assert props.render_flush is False

    def test_imports_edge_classification_props_from_drawing_pset(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        pset = ifcopenshell.api.pset.add_pset(ifc, product=drawing, name="EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(
            ifc,
            pset=pset,
            properties={
                "UseEdgeClassification": True,
                "RenderCreases": False,
                "ValleyAngleMinDegrees": 8.0,
                "RenderSharp": False,
                "RidgeAngleMinDegrees": 30.0,
                "RenderFlush": True,
            },
        )
        camera = bpy.data.cameras.new("Camera")

        subject.import_camera_props(drawing, camera)

        props = subject.get_camera_props(camera)
        assert props.use_edge_classification is True
        assert props.render_creases is False
        assert props.valley_angle_min_degrees == pytest.approx(8.0)
        assert props.render_sharp is False
        assert props.ridge_angle_min_degrees == pytest.approx(30.0)
        assert props.render_flush is True


class TestSyncPerspectiveCameraShifts(NewFile):
    def test_round_trips_perspective_camera_shifts_through_drawing_pset(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        camera = bpy.data.cameras.new("Camera")
        camera.type = "PERSP"
        camera.shift_x = 0.25
        camera.shift_y = -0.5

        subject.sync_perspective_camera_shifts(drawing, camera)

        pset = ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing")
        assert pset["PerspectiveShiftX"] == pytest.approx(0.25)
        assert pset["PerspectiveShiftY"] == pytest.approx(-0.5)

        reloaded_camera = bpy.data.cameras.new("ReloadedCamera")
        reloaded_camera.type = "PERSP"
        subject.import_camera_props(drawing, reloaded_camera)

        assert reloaded_camera.shift_x == pytest.approx(0.25)
        assert reloaded_camera.shift_y == pytest.approx(-0.5)

    def test_ignores_non_perspective_camera_shifts(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        camera = bpy.data.cameras.new("Camera")
        camera.type = "ORTHO"
        camera.shift_x = 0.25
        camera.shift_y = -0.5

        subject.sync_perspective_camera_shifts(drawing, camera)

        assert ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing") is None


class TestCreateSvgSheet(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        ifcopenshell.api.root.create_entity(ifc, ifc_class="IfcProject")
        tool.Ifc.set(ifc)
        ifc_path = Path("test/files/temp/test.ifc").absolute()
        bpy.ops.bim.save_project(filepath=str(ifc_path), should_save_as=True)
        document = ifc.createIfcDocumentInformation(
            Identification="X",
            Name="FOOBAR",
            Scope="SHEET",
            Location=(ifc_path.parent / "layouts" / "X - FOOBAR.svg").as_posix(),
        )
        uri = subject.create_svg_sheet(document, "A1")
        assert uri.endswith(".svg")
        assert os.path.isfile(uri)


class TestDeleteCollection(NewFile):
    def test_run(self):
        collection = bpy.data.collections.new("Foobar")
        subject.delete_collection(collection)
        assert not bpy.data.collections.get("Foobar")


class TestDeleteDrawingElements(NewFile):
    def test_run(self):
        assert bpy.context.scene
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", bpy.data.meshes.new("Mesh"))
        collection = bpy.data.collections.new("Collection")
        bpy.context.scene.collection.children.link(collection)
        collection.objects.link(obj)
        element = ifc.createIfcAnnotation(GlobalId=ifcopenshell.guid.new())
        tool.Ifc.link(element, obj)

        element_id = element.id()
        subject.delete_drawing_elements([element])
        try:
            ifc.by_id(element_id)
            assert False
        except:
            pass
        assert bpy.data.objects.get("Object") is None


class TestDisableEditingDrawings(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_drawings = True
        subject.disable_editing_drawings()
        assert props.is_editing_drawings == False


class TestDisableEditingSchedules(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_schedules = True
        subject.disable_editing_schedules()
        assert props.is_editing_schedules == False


class TestDisableEditingReferences(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_references = True
        subject.disable_editing_references()
        assert props.is_editing_references == False


class TestDisableEditingSheets(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_sheets = True
        subject.disable_editing_sheets()
        assert props.is_editing_sheets == False


class TestEditTextLiterals(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        element = ifc.createIfcAnnotation()
        element.Representation = ifc.createIfcProductDefinitionShape()
        context = ifc.createIfcGeometricRepresentationSubContext(ContextType="Plan", ContextIdentifier="Annotation")
        item = ifc.createIfcTextLiteralWithExtent(Literal="Literal", Path="RIGHT", BoxAlignment="bottom-left")
        builder = ShapeBuilder(tool.Ifc.get())
        polyline = builder.polyline([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
        representation = ifc.createIfcShapeRepresentation(ContextOfItems=context, Items=[item, polyline])
        element.Representation.Representations = [representation]
        tool.Ifc.link(element, obj)
        literal_attributes = [
            {
                "Literal": "Foo",
                "Path": "RIGHT",
                "BoxAlignment": "bottom-left",
            }
        ]
        subject.edit_text_literals(obj, literal_attributes)
        assert len(ifc.by_type("IfcTextLiteralWithExtent")) == 1
        literal = ifc.by_type("IfcTextLiteralWithExtent")[0]
        assert literal in representation.Items
        assert literal.Literal == "Foo"


class TestDisableEditingText(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        props = tool.Drawing.get_text_props(obj)
        props.is_editing = True
        subject.disable_editing_text(obj)

        # Props might get invalidated, since no properties set.
        props = tool.Drawing.get_text_props(obj)
        assert props.is_editing == False


class TestDisableEditingAssignedProduct(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        props = subject.get_object_assigned_product_props(obj)
        props.is_editing_product = True
        subject.disable_editing_assigned_product(obj)
        assert props.is_editing_product == False


class TestEnableEditing(NewFile):
    def test_run(self):
        assert bpy.context.scene
        obj = bpy.data.objects.new("Object", None)
        bpy.context.scene.collection.objects.link(obj)
        subject.enable_editing(obj)
        assert obj in bpy.context.selected_objects


class TestEnableEditingDrawings(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_drawings = False
        subject.enable_editing_drawings()
        assert props.is_editing_drawings == True


class TestEnableEditingSchedules(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_schedules = False
        subject.enable_editing_schedules()
        assert props.is_editing_schedules == True


class TestEnableEditingReferences(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_references = False
        subject.enable_editing_references()
        assert props.is_editing_references == True


class TestEnableEditingSheets(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.is_editing_sheets = False
        subject.enable_editing_sheets()
        assert props.is_editing_sheets == True


class TestEnableEditingText(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        subject.enable_editing_text(obj)
        props = tool.Drawing.get_text_props(obj)
        assert props.is_editing == True


class TestEnableEditingAssignedProduct(NewFile):
    def test_run(self):
        obj = bpy.data.objects.new("Object", None)
        props = subject.get_object_assigned_product_props(obj)
        subject.enable_editing_assigned_product(obj)
        assert props.is_editing_product == True


class TestEnsureUniqueDrawingName(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        assert subject.ensure_unique_drawing_name("FOOBAR") == "FOOBAR"
        ifc.createIfcAnnotation(Name="FOOBAR", ObjectType="DRAWING")
        assert subject.ensure_unique_drawing_name("FOOBAR") == "FOOBAR-X"
        ifc.createIfcAnnotation(Name="FOOBAR-X", ObjectType="DRAWING")
        assert subject.ensure_unique_drawing_name("FOOBAR") == "FOOBAR-X-X"


class TestEnsureUniqueIdentification(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        assert subject.ensure_unique_identification("FOOBAR") == "FOOBAR"
        ifc.createIfcDocumentInformation(Identification="FOOBAR", Scope="SHEET")
        assert subject.ensure_unique_identification("FOOBAR") == "FOOBAR-X"
        ifc.createIfcDocumentInformation(Identification="FOOBAR-X", Scope="SHEET")
        assert subject.ensure_unique_identification("FOOBAR") == "FOOBAR-X-X"

    def test_unique_document_id_ifc2x3(self):
        ifc = ifcopenshell.file(schema="IFC2X3")
        tool.Ifc.set(ifc)
        assert subject.ensure_unique_identification("FOOBAR") == "FOOBAR"
        ifc.createIfcDocumentInformation(DocumentId="FOOBAR", Scope="SHEET")
        assert subject.ensure_unique_identification("FOOBAR") == "FOOBAR-X"
        ifc.createIfcDocumentInformation(DocumentId="FOOBAR-X", Scope="SHEET")
        assert subject.ensure_unique_identification("FOOBAR") == "FOOBAR-X-X"


class TestExportTextLiteralAttributes(NewFile):
    def test_run(self):
        TestImportTextAttributes().test_run()
        assert subject.export_text_literal_attributes(bpy.data.objects["Object"]) == [
            {
                "Literal": "Literal",
                "Path": "RIGHT",
                "BoxAlignment": "bottom-left",
            }
        ]


class TestGetAnnotationContext(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        context = ifc.createIfcGeometricRepresentationSubContext(
            ContextType="Plan", ContextIdentifier="Annotation", TargetView="PLAN_VIEW"
        )
        context2 = ifc.createIfcGeometricRepresentationSubContext(
            ContextType="Model", ContextIdentifier="Annotation", TargetView="ELEVATION_VIEW"
        )
        context3 = ifc.createIfcGeometricRepresentationSubContext(
            ContextType="Model", ContextIdentifier="Annotation", TargetView="PLAN_VIEW"
        )
        tool.Ifc.set(ifc)
        assert subject.get_annotation_context("PLAN_VIEW") == context
        assert subject.get_annotation_context("ELEVATION_VIEW") == context2
        assert subject.get_annotation_context("PLAN_VIEW", "FALL") == context3


class TestGetBodyContext(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        context = ifc.createIfcGeometricRepresentationSubContext(
            ContextType="Model", ContextIdentifier="Body", TargetView="MODEL_VIEW"
        )
        tool.Ifc.set(ifc)
        assert subject.get_body_context() == context


class TestGetDefaultMetadata(NewFile):
    def test_run(self):
        prefs = tool.Blender.get_addon_preferences()
        original = prefs.doc.metadata_default
        try:
            prefs.doc.metadata_default = " Name, id "
            assert subject.get_default_metadata() == "Name, id"
            prefs.doc.metadata_default = "  "
            assert subject.get_default_metadata() is None
        finally:
            prefs.doc.metadata_default = original


class TestGetDocumentUri(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        document = ifc.createIfcDocumentInformation(
            Identification="X", Name="FOOBAR", Scope="SHEET", Location="Location"
        )
        assert subject.get_document_uri(document) == os.path.abspath(os.path.join(tool.Ifc.get_path(), "Location"))

    def test_get_indirect_locations(self):
        ifc = ifcopenshell.file()
        document = ifc.createIfcDocumentInformation(Identification="X", Name="FOOBAR", Scope="SHEET")
        reference = ifc.createIfcDocumentReference(Location="Location", ReferencedDocument=document)
        assert subject.get_document_uri(document) == os.path.abspath(os.path.join(tool.Ifc.get_path(), "Location"))
        assert subject.get_document_uri(reference) == os.path.abspath(os.path.join(tool.Ifc.get_path(), "Location"))

    def test_run_ifc2x3(self):
        ifc = ifcopenshell.file(schema="IFC2X3")
        tool.Ifc.set(ifc)
        reference = ifc.createIfcDocumentReference(Location="Location")
        document = ifc.createIfcDocumentInformation(
            DocumentId="X", Name="FOOBAR", Scope="SHEET", DocumentReferences=[reference]
        )
        assert subject.get_document_uri(document) == os.path.abspath(os.path.join(tool.Ifc.get_path(), "Location"))
        assert subject.get_document_uri(reference) == os.path.abspath(os.path.join(tool.Ifc.get_path(), "Location"))


class TestGetDrawingCollection(NewFile):
    def test_run(self):
        assert bpy.context.scene
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        collection = bpy.data.collections.new("Collection")
        bpy.context.scene.collection.children.link(collection)
        collection.objects.link(obj)
        props = tool.Blender.get_object_bim_props(obj)
        props.collection = collection
        collection.BIMCollectionProperties.obj = obj

        element = ifc.createIfcAnnotation()
        tool.Ifc.link(element, obj)
        assert subject.get_drawing_collection(element) == collection


class TestGetDrawingGroup(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcAnnotation()
        group = ifcopenshell.api.group.add_group(ifc)
        group.ObjectType = "DRAWING"
        ifcopenshell.api.group.assign_group(ifc, products=[element], group=group)
        assert subject.get_drawing_group(element) == group


class TestGetGroupDrawing(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        group = ifcopenshell.api.group.add_group(ifc)
        group.ObjectType = "DRAWING"
        ifcopenshell.api.group.assign_group(ifc, products=[drawing], group=group)
        assert subject.get_group_drawing(group) == drawing

    def test_ignores_groups_that_are_not_drawings(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        group = ifcopenshell.api.group.add_group(ifc)
        ifcopenshell.api.group.assign_group(ifc, products=[drawing], group=group)
        assert subject.get_group_drawing(group) is None


class TestGetDrawingTargetView(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcAnnotation()
        pset = ifcopenshell.api.pset.add_pset(ifc, product=element, name="EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"TargetView": "PLAN_VIEW"})
        assert subject.get_drawing_target_view(element) == "PLAN_VIEW"


class TestGetGroupElements(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        element = ifc.createIfcAnnotation()
        group = ifcopenshell.api.group.add_group(ifc)
        ifcopenshell.api.group.assign_group(ifc, products=[element], group=group)
        assert subject.get_group_elements(group) == (element,)


class TestGetIfcRepresentationClass(NewFile):
    def test_run(self):
        assert subject.get_ifc_representation_class("TEXT") == "IfcTextLiteral"
        assert subject.get_ifc_representation_class("TEXT_LEADER") == "IfcGeometricCurveSet/IfcTextLiteral"
        assert subject.get_ifc_representation_class("FOOBAR") == ""


class TestGetName(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        assert subject.get_name(ifc.createIfcWall(Name="Foobar")) == "Foobar"


class TestGenerateDrawingMatrix(NewFile):
    def test_returning_the_origin_as_a_fallback(self):
        assert subject.generate_drawing_matrix("PLAN_VIEW", 0) == mathutils.Matrix()

    def test_creating_a_plan_view_at_the_cursor_at_a_storey(self):
        assert bpy.context.scene
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        element = ifc.createIfcBuildingStorey()
        tool.Ifc.link(element, obj)
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world[2][3] = 3
        bpy.context.scene.cursor.location = (1.0, 2.0, 0.0)
        m = subject.generate_drawing_matrix("PLAN_VIEW", element.id())
        assert round(m[0][3], 3) == 1
        assert round(m[1][3], 3) == 2
        assert round(m[2][3], 3) == 4.6

    def test_creating_an_rcp_at_the_origin(self):
        assert subject.generate_drawing_matrix("REFLECTED_PLAN_VIEW", 0) == mathutils.Matrix(
            ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, -1, 0), (0, 0, 0, 1))
        )

    def test_creating_an_rcp_at_the_cursor_at_a_storey(self):
        assert bpy.context.scene
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        element = ifc.createIfcBuildingStorey()
        tool.Ifc.link(element, obj)
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world[2][3] = 3
        bpy.context.scene.cursor.location = (1.0, 2.0, 0.0)
        assert subject.generate_drawing_matrix("REFLECTED_PLAN_VIEW", element.id()) == mathutils.Matrix(
            ((1, 0, 0, 1), (0, 1, 0, 2), (0, 0, -1, 3 + 1.6), (0, 0, 0, 1))
        )

    def test_creating_a_north_elevation_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("ELEVATION_VIEW", "NORTH") == mathutils.Matrix(
            ((-1, 0, 0, 1), (0, 0, 1, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_a_south_elevation_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("ELEVATION_VIEW", "SOUTH") == mathutils.Matrix(
            ((1, 0, 0, 1), (0, 0, -1, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_an_east_elevation_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("ELEVATION_VIEW", "EAST") == mathutils.Matrix(
            ((0, 0, 1, 1), (1, 0, 0, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_a_west_elevation_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("ELEVATION_VIEW", "WEST") == mathutils.Matrix(
            ((0, 0, -1, 1), (-1, 0, 0, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_a_north_section_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("SECTION_VIEW", "NORTH") == mathutils.Matrix(
            ((1, 0, 0, 1), (0, 0, -1, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_a_south_section_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("SECTION_VIEW", "SOUTH") == mathutils.Matrix(
            ((-1, 0, 0, 1), (0, 0, 1, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_an_east_section_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("SECTION_VIEW", "EAST") == mathutils.Matrix(
            ((0, 0, -1, 1), (-1, 0, 0, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_creating_a_west_section_at_the_cursor(self):
        assert bpy.context.scene
        bpy.context.scene.cursor.location = (1.0, 2.0, 3.0)
        assert subject.generate_drawing_matrix("SECTION_VIEW", "WEST") == mathutils.Matrix(
            ((0, 0, 1, 1), (1, 0, 0, 2), (0, 1, 0, 3), (0, 0, 0, 1))
        )

    def test_aligning_model_view_camera_to_viewport(self):
        assert (space := tool.Blender.get_view3d_space())
        assert (r3d := space.region_3d)
        viewport = r3d.view_matrix.inverted()
        generated = subject.generate_drawing_matrix("MODEL_VIEW", "PERSPECTIVE")
        assert np.allclose(generated, viewport)
        generated = subject.generate_drawing_matrix("MODEL_VIEW", "ORTHOGRAPHIC")
        assert np.allclose(generated, viewport)


class TestGenerateSheetIdentification(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        assert subject.generate_sheet_identification() == "A01"
        document = ifc.createIfcDocumentInformation(Scope="SHEET")
        assert subject.generate_sheet_identification() == "A02"


class TestGetTextLiteral(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        element = ifc.createIfcAnnotation()
        element.Representation = ifc.createIfcProductDefinitionShape()
        context = ifc.createIfcGeometricRepresentationSubContext(ContextType="Plan", ContextIdentifier="Annotation")
        item = ifc.createIfcTextLiteralWithExtent(Literal="Literal", Path="RIGHT", BoxAlignment="bottom-left")
        representation = ifc.createIfcShapeRepresentation(ContextOfItems=context, Items=[item])
        element.Representation.Representations = [representation]
        element.ObjectType = "TEXT"  # TODO: double check if it's valid to set this
        tool.Ifc.link(element, obj)
        assert subject.get_text_literal(obj) == item


class TestGetAssignedProduct(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        wall = ifc.createIfcWall()
        label = ifc.createIfcAnnotation()
        ifcopenshell.api.drawing.assign_product(ifc, relating_product=wall, related_object=label)
        assert subject.get_assigned_product(label) == wall


class TestImportDrawings(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        drawing = ifc.createIfcAnnotation(Name="FOOBAR", ObjectType="DRAWING")
        pset = ifcopenshell.api.pset.add_pset(ifc, product=drawing, name="EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"TargetView": "PLAN_VIEW"})
        subject.import_drawings()
        props = tool.Drawing.get_document_props()
        for d in props.drawings:
            d.is_expanded = True
        subject.import_drawings()
        assert props.drawings[1].target_view == "PLAN_VIEW"
        assert props.drawings[2].ifc_definition_id == drawing.id()
        assert props.drawings[2].name == "FOOBAR"


class TestImportSchedules(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        ifc.createIfcDocumentInformation(Identification="Y", Name="FOOBAZ")
        document = ifc.createIfcDocumentInformation(Identification="X", Name="FOOBAR", Scope="SCHEDULE")
        subject.import_documents("SCHEDULE")
        props = tool.Drawing.get_document_props()
        assert props.schedules[0].ifc_definition_id == document.id()
        assert props.schedules[0].identification == "X"
        assert props.schedules[0].name == "FOOBAR"

    def test_run_ifc2x3(self):
        ifc = ifcopenshell.file(schema="IFC2X3")
        tool.Ifc.set(ifc)
        ifc.createIfcDocumentInformation(DocumentId="Y", Name="FOOBAZ")
        document = ifc.createIfcDocumentInformation(DocumentId="X", Name="FOOBAR", Scope="SCHEDULE")
        subject.import_documents("SCHEDULE")
        props = tool.Drawing.get_document_props()
        assert props.schedules[0].ifc_definition_id == document.id()
        assert props.schedules[0].identification == "X"
        assert props.schedules[0].name == "FOOBAR"


class TestImportReferences(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        ifc.createIfcDocumentInformation(Identification="Y", Name="FOOBAZ")
        document = ifc.createIfcDocumentInformation(Identification="X", Name="FOOBAR", Scope="REFERENCE")
        subject.import_documents("REFERENCE")
        props = tool.Drawing.get_document_props()
        assert props.references[0].ifc_definition_id == document.id()
        assert props.references[0].identification == "X"
        assert props.references[0].name == "FOOBAR"

    def test_run_ifc2x3(self):
        ifc = ifcopenshell.file(schema="IFC2X3")
        tool.Ifc.set(ifc)
        ifc.createIfcDocumentInformation(DocumentId="Y", Name="FOOBAZ")
        document = ifc.createIfcDocumentInformation(DocumentId="X", Name="FOOBAR", Scope="REFERENCE")
        subject.import_documents("REFERENCE")
        props = tool.Drawing.get_document_props()
        assert props.references[0].ifc_definition_id == document.id()
        assert props.references[0].identification == "X"
        assert props.references[0].name == "FOOBAR"


class TestImportSheets(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        ifc.createIfcDocumentInformation(Identification="Y", Name="FOOBAZ")
        document = ifc.createIfcDocumentInformation(Identification="X", Name="FOOBAR", Scope="SHEET")
        subject.import_sheets()
        props = tool.Drawing.get_document_props()
        assert props.sheets[0].ifc_definition_id == document.id()
        assert props.sheets[0].identification == "X"
        assert props.sheets[0].name == "FOOBAR"

    def test_run_ifc2x3(self):
        ifc = ifcopenshell.file(schema="IFC2X3")
        tool.Ifc.set(ifc)
        ifc.createIfcDocumentInformation(DocumentId="Y", Name="FOOBAZ")
        document = ifc.createIfcDocumentInformation(DocumentId="X", Name="FOOBAR", Scope="SHEET")
        subject.import_sheets()
        props = tool.Drawing.get_document_props()
        assert props.sheets[0].ifc_definition_id == document.id()
        assert props.sheets[0].identification == "X"
        assert props.sheets[0].name == "FOOBAR"


class TestImportTextAttributes(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        obj = bpy.data.objects.new("Object", None)
        element = ifc.createIfcAnnotation()
        element.Representation = ifc.createIfcProductDefinitionShape()
        context = ifc.createIfcGeometricRepresentationSubContext(ContextType="Plan", ContextIdentifier="Annotation")
        item = ifc.createIfcTextLiteralWithExtent(Literal="Literal", Path="RIGHT", BoxAlignment="bottom-left")
        representation = ifc.createIfcShapeRepresentation(ContextOfItems=context, Items=[item])
        element.Representation.Representations = [representation]
        element.ObjectType = "TEXT"
        tool.Ifc.link(element, obj)

        subject.import_text_attributes(obj)

        props = tool.Drawing.get_text_props(obj)
        assert props.font_size == "2.5"

        literal_props = props.literals[0]
        assert literal_props.ifc_definition_id == item.id()
        assert literal_props.attributes["Literal"].string_value == "Literal"
        assert literal_props.attributes["Path"].enum_value == "RIGHT"
        assert literal_props.attributes["BoxAlignment"].string_value == "bottom-left"
        assert literal_props.align_vertical == "bottom"
        assert literal_props.align_horizontal == "left"
        assert props.align_vertical == "bottom"
        assert props.align_horizontal == "left"


class TestReplaceTextLiteralVariables(NewFile):
    def test_using_attribute_variables(self):
        ifc = ifcopenshell.file()
        wall = ifc.create_entity("IfcWall", Name="Baz")
        text = "Foo {{Name}} Bar"
        updated_text = subject.replace_text_literal_variables(text, wall)
        assert updated_text == "Foo Baz Bar"

    def test_using_property_variables(self):
        ifc = ifcopenshell.file()

        wall = ifc.createIfcWall()
        pset = ifcopenshell.api.pset.add_pset(ifc, name="Custom_Pset", product=wall)
        ifcopenshell.api.pset.edit_pset(ifc, pset=pset, properties={"Key": "Baz"})
        text = "Foo {{Custom_Pset.Key}} Bar"

        updated_text = subject.replace_text_literal_variables(text, wall)
        assert updated_text == "Foo Baz Bar"


class TestEditText(NewFile):
    def test_change_text_font_size(self):
        TestGetTextLiteral().test_run()
        obj = bpy.data.objects["Object"]
        assert DecoratorData.get_text_data(obj)["FontSize"] == 2.5

        with bpy.context.temp_override(active_object=obj):
            bpy.ops.bim.enable_editing_text()
            props = tool.Drawing.get_text_props(obj)
            props.font_size = "7.0"
            bpy.ops.bim.edit_text()
        annotation_classes = ifcopenshell.util.element.get_pset(tool.Ifc.get_entity(obj), "EPset_Annotation", "Classes")
        assert "title" in annotation_classes
        assert DecoratorData.get_text_data(obj)["FontSize"] == 7.0

    def test_add_second_literal(self, setup=True):
        if setup:
            TestGetTextLiteral().test_run()
        obj = bpy.data.objects["Object"]
        with bpy.context.temp_override(active_object=obj):
            bpy.ops.bim.enable_editing_text()
            bpy.ops.bim.add_text_literal()
            props = tool.Drawing.get_text_props(obj)
            literal = props.literals[1]
            literal.attributes["Literal"].string_value = "test_value"
            bpy.ops.bim.edit_text()

        ifc = tool.Ifc.get()
        assert ifc.by_type("IfcTextLiteralWithExtent")[1].Literal == "test_value"


class TestDisableTextEditing(NewFile):
    def test_disable_text_editing(self):
        # add second literal and change font size to test disable editing keeps those changes.
        TestEditText.test_change_text_font_size(self)  # Set font size to "7.0".
        TestEditText.test_add_second_literal(self, setup=False)

        obj = bpy.data.objects["Object"]
        props = tool.Drawing.get_text_props(obj)
        assert obj is not None, obj
        with bpy.context.temp_override(active_object=obj):
            bpy.ops.bim.enable_editing_text()
            bpy.ops.bim.remove_text_literal(literal_prop_id=1)
            props.literals[0].attributes["Literal"].string_value = "changed_value"
            props.font_size = "2.5"
            bpy.ops.bim.disable_editing_text()

        ifc = tool.Ifc.get()
        # Test font size.
        annotation_classes = ifcopenshell.util.element.get_pset(tool.Ifc.get_entity(obj), "EPset_Annotation", "Classes")
        assert "title" in annotation_classes
        text_data = DecoratorData.get_text_data(obj)
        assert text_data["FontSize"] == 7.0

        # Test second literal is present.
        assert text_data["Literals"][1]["Literal"] == "test_value"
        assert ifc.by_type("IfcTextLiteralWithExtent")[1].Literal == "test_value"

        # Test first literal value is unchanged.
        assert text_data["Literals"][0]["Literal"] == "Literal"
        assert ifc.by_type("IfcTextLiteralWithExtent")[0].Literal == "Literal"


class TestImportAssignedProduct(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        wall = ifc.createIfcWall()
        label = ifc.createIfcAnnotation()
        ifcopenshell.api.drawing.assign_product(ifc, relating_product=wall, related_object=label)
        wall_obj = bpy.data.objects.new("Object", None)
        label_obj = bpy.data.objects.new("Object", None)
        tool.Ifc.link(wall, wall_obj)
        tool.Ifc.link(label, label_obj)
        subject.import_assigned_product(label_obj)
        props = subject.get_object_assigned_product_props(label_obj)
        assert props.relating_product == wall_obj

    def test_doing_nothing_if_no_product_to_import(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        label = ifc.createIfcAnnotation()
        label_obj = bpy.data.objects.new("Object", None)
        tool.Ifc.link(label, label_obj)
        subject.import_assigned_product(label_obj)
        props = subject.get_object_assigned_product_props(label_obj)
        assert props.relating_product is None


class TestOpenSchedule(NewFile):
    def open_spreadsheet(self):
        pass


class TestOpenReference(NewFile):
    def open_svg(self):
        pass


class TestOpenSvg(NewFile):
    def test_nothing(self):
        pass


class TestRunRootAssignClassOperator(NewFile):
    def test_nothing(self):
        pass


class TestSetDrawingCollectionName(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        group = ifc.createIfcGroup(Name="Foobaz")
        collection = bpy.data.collections.new("Foobar")
        subject.set_drawing_collection_name(group, collection)
        assert collection.name == "IfcGroup/Foobaz"


class TestSetName(NewFile):
    def test_run(self):
        ifc = ifcopenshell.file()
        drawing = ifc.createIfcAnnotation()
        subject.set_name(drawing, "Name")
        assert drawing.Name == "Name"


class TestShowDecorations(NewFile):
    def test_run(self):
        props = tool.Drawing.get_document_props()
        props.should_draw_decorations = False
        subject.show_decorations()
        assert props.should_draw_decorations is True


class TestDrawingMaintainingSheetPosition(NewFile):
    def get_sheet_drawing_data(self, layout_path: Path) -> dict[str, tuple[float, ...]]:
        SVG = "{http://www.w3.org/2000/svg}"
        ET.register_namespace("", SVG)
        layout_tree = ET.parse(layout_path)
        layout_root = layout_tree.getroot()

        drawing_view = layout_root.findall(f'{SVG}g[@data-type="drawing"]')[0]

        drawing_data: dict[str, tuple[float, ...]] = {}
        for image in drawing_view.findall(f"{SVG}image"):
            attribs = ["x", "y", "width", "height"]
            image_type = image.attrib["data-type"]
            drawing_data[image_type] = tuple([round(float(image.attrib[attr]), 2) for attr in attribs])

        return drawing_data

    def test_run(self):
        props = tool.Drawing.get_document_props()
        bpy.ops.bim.create_project()
        tool.Project.save_test_project()
        ifc = tool.Ifc.get()
        sheet_path = Path(tool.Ifc.get_path()).parent / "layouts" / "A01 - UNTITLED.svg"

        bpy.ops.mesh.primitive_cube_add(size=10, location=(0, 0, 4))
        obj = bpy.data.objects["Cube"]
        bpy.ops.bim.assign_class(ifc_class="IfcActuator", predefined_type="ELECTRICACTUATOR", userdefined_type="")

        bpy.ops.bim.load_sheets()
        bpy.ops.bim.add_sheet()

        bpy.ops.bim.load_drawings()
        for d in props.drawings:
            d.is_expanded = True
        bpy.ops.bim.add_drawing()

        drawing = ifc.by_type("IfcAnnotation")[0]
        for i, d in enumerate(props.drawings):
            if d.ifc_definition_id == drawing.id():
                props.active_drawing_index = i
        bpy.ops.bim.activate_drawing(drawing=drawing.id())
        bpy.ops.bim.create_drawing()
        bpy.ops.bim.add_drawing_to_sheet()
        bpy.ops.bim.open_sheet()

        # uncomment if debugging
        # without `sleep` `bim.open_sheet` tend to open sheet in browser
        # with PLAN_VIEW.svg that will be created only later
        # from time import sleep
        # sleep(0.1)

        # check drawing default position
        drawing_data = self.get_sheet_drawing_data(sheet_path)
        assert drawing_data["foreground"] == (30.0, 30.0, 500.0, 500.0)
        assert drawing_data["view-title"] == (30.0, 535.0, 50.22, 10.0)

        assert (scene := bpy.context.scene) and (camera := scene.camera)
        props = tool.Drawing.get_camera_props(camera)
        props.width = 25
        props.height = 25
        tool.Blender.force_depsgraph_update()

        bpy.ops.bim.create_drawing()
        bpy.ops.bim.open_sheet()

        assert sheet_path.is_file(), f"Sheet path {sheet_path} doesn't exist"

        # check drawing position on the sheet
        drawing_data = self.get_sheet_drawing_data(sheet_path)
        assert drawing_data["foreground"] == (30.0, 30.0, 500.0, 500.0)
        assert drawing_data["view-title"] == (30.0, 535.0, 50.22, 10.0)


class TestDrawingStyles(NewFile):
    def setup_project_with_drawing(self):
        bpy.ops.bim.create_project()
        tool.Project.save_test_project()
        bpy.ops.bim.load_drawings()
        bpy.ops.bim.add_drawing()
        ifc = tool.Ifc.get()
        drawing = ifc.by_type("IfcAnnotation")[0]
        bpy.ops.bim.toggle_target_view(option="EXPAND", target_view="PLAN_VIEW")
        props = tool.Drawing.get_document_props()
        props.active_drawing_index = 2
        bpy.ops.bim.activate_drawing(drawing=drawing.id())
        props = tool.Drawing.get_document_props()
        self.drawing_styles = props.drawing_styles

    def test_drawing_styles_are_loaded_even_if_underlay_is_inactive(self):
        self.setup_project_with_drawing()
        assert len(self.drawing_styles) == 3

    def test_drawing_styles_reload(self):
        self.setup_project_with_drawing()
        self.drawing_styles.clear()
        bpy.ops.bim.reload_drawing_styles()
        assert len(self.drawing_styles) == 3


class TestAddReferenceImage(NewFile):
    def test_run(self):
        props = tool.Project.get_project_props()
        props.template_file = "0"
        bpy.ops.bim.create_project()
        ifc_path = Path("test/files/temp/test.ifc").absolute()
        bpy.ops.bim.save_project(filepath=str(ifc_path), should_save_as=True)

        filepath = Path("test/files/image.jpg").absolute()
        bpy.ops.bim.add_reference_image(filepath=str(filepath), x_length=3.53982, y_length=2.0)

        obj = bpy.data.objects["IfcAnnotation/image"]
        assert obj is not None
        assert tool.Cad.are_vectors_equal(obj.dimensions, Vector((3.53982, 2.0, 0.0)))

        material = obj.active_material
        assert material
        assert material.name == "image"
        assert tool.Blender.get_ifc_definition_id(material) != 0

        style = tool.Ifc.get_entity(material)
        assert style
        styled_items = set(tool.Style.get_styled_items(style))
        representation_items = set(tool.Geometry.get_active_representation(obj).Items)
        assert styled_items == representation_items

        material_nodes = material.node_tree.nodes
        texture_filepath = material_nodes["Image Texture"].image.filepath
        texture_filepath = Path(tool.Blender.blender_path_to_posix(texture_filepath))
        assert texture_filepath == filepath

        uv_node = material_nodes["Texture Coordinate"]
        assert len(uv_node.outputs["Generated"].links[:]) == 1

    def test_image_goes_on_existing_drawing_annotation(self):
        bpy.ops.bim.create_project()
        tool.Project.save_test_project()
        bpy.ops.bim.load_drawings()
        bpy.ops.bim.add_drawing()
        ifc_file = tool.Ifc.get()
        drawing = ifc_file.by_type("IfcAnnotation")[0]
        bpy.ops.bim.activate_drawing(drawing=drawing.id())

        obj = bonsai.core.drawing.add_annotation(
            tool.Ifc, tool.Collector, tool.Drawing, drawing=drawing, object_type="IMAGE", relating_type=None
        )
        element = tool.Ifc.get_entity(obj)
        placement = obj.matrix_world.copy()
        n_annotations = len(ifc_file.by_type("IfcAnnotation"))

        filepath = Path("test/files/image.jpg").absolute()
        bpy.ops.bim.add_reference_image(
            filepath=str(filepath), x_length=3.53982, y_length=2.0, existing_object_by_name=obj.name
        )

        assert len(ifc_file.by_type("IfcAnnotation")) == n_annotations
        assert tool.Ifc.get_entity(obj) == element
        assert tool.Drawing.get_drawing_group(drawing) in [
            r.RelatingGroup for r in element.HasAssignments if r.is_a("IfcRelAssignsToGroup")
        ]
        assert [r.RepresentationType for r in element.Representation.Representations] == ["Tessellation"]
        assert tool.Cad.are_vectors_equal(obj.matrix_world.translation, placement.translation)
        assert tool.Cad.are_vectors_equal(obj.dimensions, Vector((3.53982, 2.0, 0.0)))
        assert obj.active_material and obj.active_material.name == "image"


class TestIsDrawingActive(NewFile):
    def test_no_active_camera(self):
        bpy.context.scene.camera = None
        assert subject.is_drawing_active() is False

    def test_active_camera_without_ifc_definition(self):
        bpy.context.scene.camera = subject.create_camera("Camera", mathutils.Matrix(), "PERSPECTIVE", "PLAN_VIEW")
        assert subject.is_drawing_active() is False

    def test_ifc_linked_camera_in_background_mode(self):
        ifc = ifcopenshell.file()
        tool.Ifc.set(ifc)
        camera_obj = subject.create_camera("Camera", mathutils.Matrix(), "PERSPECTIVE", "PLAN_VIEW")
        drawing = ifc.createIfcAnnotation(ObjectType="DRAWING")
        tool.Ifc.link(drawing, camera_obj)
        bpy.context.scene.camera = camera_obj

        # The test suite itself runs Blender in background mode, where no
        # VIEW_3D area can ever exist -- this is exactly the case the fix
        # addresses, so this assertion documents that assumption.
        assert bpy.app.background is True
        assert subject.is_drawing_active() is True


class SheetOnDisk:
    """A sheet, its layout and its drawings, as files and as a model.

    The code under test decides which file on disk belongs to which sheet, so
    the files have to be real. Locations are absolute, which is what Bonsai
    writes for a project whose IFC has been saved.
    """

    def __init__(self, tmp_path, identification="A01", name="PLANS"):
        self.ifc = ifcopenshell.file()
        tool.Ifc.set(self.ifc)
        self.layouts = tmp_path / "layouts"
        self.drawings = tmp_path / "drawings"
        self.layouts.mkdir(exist_ok=True)
        self.drawings.mkdir(exist_ok=True)
        self.sheet = self.ifc.createIfcDocumentInformation(
            Identification=identification, Name=name, Scope="SHEET"
        )
        self.layout_path = str(self.layouts / f"{identification} - {name}.svg")
        self.ifc.createIfcDocumentReference(
            Location=self.layout_path, Description="LAYOUT", ReferencedDocument=self.sheet
        )

    def add_drawing(self, name: str, guid: str) -> str:
        """A drawing on this sheet, with its SVG. Returns the file's path."""
        path = str(self.drawings / f"{name}.svg")
        drawing = self.ifc.createIfcAnnotation(GlobalId=guid, ObjectType="DRAWING", Name=name)
        reference = self.ifc.createIfcDocumentReference(Location=path)
        self.ifc.createIfcRelAssociatesDocument(
            GlobalId=ifcopenshell.guid.new(), RelatedObjects=[drawing], RelatingDocument=reference
        )
        self.ifc.createIfcDocumentReference(
            Location=path, Description="DRAWING", ReferencedDocument=self.sheet
        )
        Path(path).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        return path

    def write_layout(self, path: str, places: "list[tuple[str, str]]") -> str:
        """A layout file placing (guid, drawing file) pairs, as Bonsai writes one."""
        groups = "".join(
            f'<g data-type="drawing" data-drawing="{guid}">'
            f'<image data-type="foreground" xlink:href="{os.path.relpath(file, os.path.dirname(path))}"/>'
            f"</g>"
            for guid, file in places
        )
        Path(path).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink">{groups}</svg>'
        )
        return path


class TestFindMovedSheetFile(NewFile):
    def test_nothing_to_find_when_the_file_is_where_the_model_says(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        model.write_layout(model.layout_path, [("0aaa", drawing)])
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") is None

    def test_finds_a_layout_renamed_in_a_session_that_was_not_saved(self, tmp_path):
        # The rename moved the file at once; the model was never saved, so it
        # still names the old one. The file that places this sheet's drawings
        # and belongs to no sheet is it.
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        moved = model.write_layout(str(model.layouts / "A99 - RENAMED.svg"), [("0aaa", drawing)])
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") == moved

    def test_never_takes_a_file_another_sheet_refers_to(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        other = model.ifc.createIfcDocumentInformation(Identification="A02", Name="DETAILS", Scope="SHEET")
        taken = model.write_layout(str(model.layouts / "A02 - DETAILS.svg"), [("0aaa", drawing)])
        model.ifc.createIfcDocumentReference(Location=taken, Description="LAYOUT", ReferencedDocument=other)
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") is None

    def test_matches_on_number_and_a_shared_drawing_when_the_sheet_was_edited_too(self, tmp_path):
        # A sheet renamed and then changed does not place exactly what the model
        # says any more, so the number plus one drawing in common carries it.
        model = SheetOnDisk(tmp_path)
        first = model.add_drawing("PLAN", "0aaa")
        model.add_drawing("SECTION", "0bbb")
        moved = model.write_layout(str(model.layouts / "A01 - PLANS AND MORE.svg"), [("0aaa", first)])
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") == moved

    def test_matches_a_sheet_with_no_drawings_by_its_number(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        moved = model.write_layout(str(model.layouts / "A01 - RENAMED.svg"), [])
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") == moved

    def test_takes_neither_of_two_candidates(self, tmp_path):
        # Moving a file is not undoable in any useful sense, so a guess is worse
        # than leaving it for the person to sort out.
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        model.write_layout(str(model.layouts / "A01 - ONE.svg"), [("0aaa", drawing)])
        model.write_layout(str(model.layouts / "A01 - TWO.svg"), [("0aaa", drawing)])
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") is None

    def test_ignores_a_file_that_shares_no_drawing_and_no_number(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        model.add_drawing("PLAN", "0aaa")
        other = model.add_drawing("SECTION", "0bbb")
        model.write_layout(str(model.layouts / "Z99 - SOMETHING ELSE.svg"), [("0bbb", other)])
        assert subject.find_moved_sheet_file(model.sheet, "LAYOUT") is None


class TestRestoreMovedSheetFiles(NewFile):
    def test_moves_the_layout_back_and_says_so(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        moved = model.write_layout(str(model.layouts / "A99 - RENAMED.svg"), [("0aaa", drawing)])

        changes = subject.restore_moved_sheet_files(model.sheet)

        assert os.path.exists(model.layout_path)
        assert not os.path.exists(moved)
        assert len(changes) == 1
        assert "A99 - RENAMED.svg" in changes[0] and "A01 - PLANS.svg" in changes[0]

    def test_does_nothing_when_the_files_are_in_place(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        model.write_layout(model.layout_path, [("0aaa", drawing)])
        assert subject.restore_moved_sheet_files(model.sheet) == []


class TestRestoreMovedDrawingFiles(NewFile):
    def test_moves_a_renamed_drawing_back_and_repoints_the_layout(self, tmp_path):
        # Renaming a drawing moves its SVG and rewrites the href in every layout
        # placing it. The layout is what still ties the GlobalId to the file.
        model = SheetOnDisk(tmp_path)
        expected = model.add_drawing("PLAN", "0aaa")
        moved = str(model.drawings / "PLAN - RENAMED.svg")
        os.rename(expected, moved)
        model.write_layout(model.layout_path, [("0aaa", moved)])

        changes = subject.restore_moved_drawing_files(model.sheet)

        assert os.path.exists(expected)
        assert not os.path.exists(moved)
        assert len(changes) == 1
        href = ET.parse(model.layout_path).getroot().find(
            './/{http://www.w3.org/2000/svg}image[@data-type="foreground"]'
        )
        assert href.get("{http://www.w3.org/1999/xlink}href").endswith("PLAN.svg")

    def test_never_takes_a_file_another_drawing_expects(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        expected = model.add_drawing("PLAN", "0aaa")
        other = model.add_drawing("SECTION", "0bbb")
        os.remove(expected)
        # The layout points this drawing at a file the model gives to another.
        model.write_layout(model.layout_path, [("0aaa", other)])

        assert subject.restore_moved_drawing_files(model.sheet) == []
        assert os.path.exists(other)
        assert not os.path.exists(expected)

    def test_a_raster_underlay_moves_with_its_drawing(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        expected = model.add_drawing("PLAN", "0aaa")
        moved = str(model.drawings / "PLAN - RENAMED.svg")
        os.rename(expected, moved)
        Path(moved[0:-4] + "-underlay.png").write_bytes(b"not really a png")
        model.write_layout(model.layout_path, [("0aaa", moved)])

        subject.restore_moved_drawing_files(model.sheet)

        assert os.path.exists(expected[0:-4] + "-underlay.png")

    def test_does_nothing_when_the_layout_already_agrees(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        model.write_layout(model.layout_path, [("0aaa", drawing)])
        assert subject.restore_moved_drawing_files(model.sheet) == []


class TestRestoreAllMovedFiles(NewFile):
    def test_every_sheet_is_checked_and_named(self, tmp_path):
        # One unsaved session can have renamed several sheets, and the operator
        # that prompts this is only ever about one of them.
        model = SheetOnDisk(tmp_path)
        drawing = model.add_drawing("PLAN", "0aaa")
        model.write_layout(str(model.layouts / "A99 - RENAMED.svg"), [("0aaa", drawing)])

        second = model.ifc.createIfcDocumentInformation(Identification="A02", Name="DETAILS", Scope="SHEET")
        second_layout = str(model.layouts / "A02 - DETAILS.svg")
        model.ifc.createIfcDocumentReference(
            Location=second_layout, Description="LAYOUT", ReferencedDocument=second
        )
        model.write_layout(str(model.layouts / "A02 - ALSO RENAMED.svg"), [])

        changes = subject.restore_all_moved_files()

        assert os.path.exists(model.layout_path)
        assert os.path.exists(second_layout)
        assert len(changes) == 2
        assert any(line.startswith("A01: ") for line in changes)
        assert any(line.startswith("A02: ") for line in changes)

class TestRemoveUnreferencedGroups(NewFile):
    """Adding a drawing writes the group at once but the reference only on save,
    so an unsaved session leaves the layout placing what the model never got.
    The reopened model is what the sheet is."""

    def _layout(self, model, places):
        """places: (file, data-id) pairs written as drawing groups."""
        groups = "".join(
            f'<g data-type="drawing" data-id="{did}" data-drawing="0g{i}">'
            f'<image data-type="foreground" xlink:href="{os.path.relpath(f, str(model.layouts))}"/>'
            f"</g>"
            for i, (f, did) in enumerate(places)
        )
        Path(model.layout_path).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink">{groups}</svg>'
        )

    def _places(self, model) -> list[str]:
        root = ET.parse(model.layout_path).getroot()
        out = []
        for g in root.findall("{http://www.w3.org/2000/svg}g"):
            image = g.find('.//{http://www.w3.org/2000/svg}image[@data-type="foreground"]')
            if image is not None:
                out.append(os.path.basename(image.get("{http://www.w3.org/1999/xlink}href")))
        return out

    def test_a_group_the_model_does_not_place_is_removed(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        kept = model.add_drawing("PLAN", "0aaa")
        stray = str(model.drawings / "NEVER SAVED.svg")
        Path(stray).write_text("<svg/>")
        self._layout(model, [(kept, 5000), (stray, 5001)])

        removed = subject.remove_unreferenced_groups(model.sheet)

        assert len(removed) == 1
        assert "NEVER SAVED.svg" in removed[0]
        assert self._places(model) == ["PLAN.svg"]

    def test_a_second_copy_of_one_drawing_is_removed(self, tmp_path):
        # One reference, three groups - what a removal that could not find its
        # group leaves behind, once adding is allowed again.
        model = SheetOnDisk(tmp_path)
        plan = model.add_drawing("PLAN", "0aaa")
        self._layout(model, [(plan, 5000), (plan, 5001), (plan, 5002)])

        removed = subject.remove_unreferenced_groups(model.sheet)

        assert len(removed) == 2
        assert self._places(model) == ["PLAN.svg"]

    def test_nothing_goes_when_the_model_accounts_for_everything(self, tmp_path):
        model = SheetOnDisk(tmp_path)
        plan = model.add_drawing("PLAN", "0aaa")
        section = model.add_drawing("SECTION", "0bbb")
        self._layout(model, [(plan, 5000), (section, 5001)])

        assert subject.remove_unreferenced_groups(model.sheet) == []
        assert self._places(model) == ["PLAN.svg", "SECTION.svg"]

    def test_a_renumbered_model_keeps_its_groups(self, tmp_path):
        # After a re-serialisation no data-id matches anything. Removing on that
        # basis would empty every sheet in the project.
        model = SheetOnDisk(tmp_path)
        plan = model.add_drawing("PLAN", "0aaa")
        section = model.add_drawing("SECTION", "0bbb")
        self._layout(model, [(plan, 999001), (section, 999002)])

        assert subject.remove_unreferenced_groups(model.sheet) == []
        assert self._places(model) == ["PLAN.svg", "SECTION.svg"]

class TestRestoreUnplacedReferences(NewFile):
    """The mirror of the above, and the way it bit in the field: drawings deleted
    in a tool were taken off the sheets, then Blender was reopened without the
    IFC having been saved, so the model was back to placing three drawings whose
    groups had gone. Bonsai's Sheets panel listed them; the sheets were empty.

    What a group would look like is Bonsai's own business and built elsewhere, so
    the builder is recorded rather than run."""

    def _layout(self, model, places):
        """places: (file, data-id) pairs written as drawing groups."""
        groups = "".join(
            f'<g data-type="drawing" data-id="{did}" data-drawing="0g{i}">'
            f'<image data-type="foreground" xlink:href="{os.path.relpath(f, str(model.layouts))}"/>'
            f"</g>"
            for i, (f, did) in enumerate(places)
        )
        Path(model.layout_path).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink">{groups}</svg>'
        )

    @pytest.fixture
    def built(self, monkeypatch):
        """What the sheet builder was asked to put back, without putting it back."""
        import bonsai.bim.module.drawing.sheeter as sheeter

        recorded = []
        monkeypatch.setattr(
            subject, "owner_of_placed_file", classmethod(lambda cls, uri: ("drawing", uri))
        )
        for name in ("add_drawing", "add_document"):
            monkeypatch.setattr(
                sheeter.SheetBuilder,
                name,
                lambda self, reference, entity, sheet, _name=name: recorded.append(
                    (_name, os.path.basename(entity))
                ),
            )
        return recorded

    def test_a_reference_with_no_group_is_put_back(self, tmp_path, monkeypatch, built):
        model = SheetOnDisk(tmp_path, monkeypatch)
        plan = model.add_drawing("PLAN", "0aaa")
        model.add_drawing("SECTION", "0bbb")
        self._layout(model, [(plan, 5000)])

        restored = subject.restore_unplaced_references(model.sheet)

        assert built == [("add_drawing", "SECTION.svg")]
        assert len(restored) == 1
        assert "SECTION.svg" in restored[0]

    def test_nothing_happens_when_every_reference_has_a_group(self, tmp_path, monkeypatch, built):
        model = SheetOnDisk(tmp_path, monkeypatch)
        plan = model.add_drawing("PLAN", "0aaa")
        section = model.add_drawing("SECTION", "0bbb")
        self._layout(model, [(plan, 5000), (section, 5001)])

        assert subject.restore_unplaced_references(model.sheet) == []
        assert built == []

    def test_a_group_whose_data_id_matches_nothing_still_counts(self, tmp_path, monkeypatch, built):
        # Ids drift when a model is re-serialised. Placing a second copy because
        # of that is how a sheet ends up showing one drawing three times.
        model = SheetOnDisk(tmp_path, monkeypatch)
        plan = model.add_drawing("PLAN", "0aaa")
        self._layout(model, [(plan, 999001)])

        assert subject.restore_unplaced_references(model.sheet) == []
        assert built == []

    def test_a_drawing_placed_twice_wants_two_groups(self, tmp_path, monkeypatch, built):
        model = SheetOnDisk(tmp_path, monkeypatch)
        plan = model.add_drawing("PLAN", "0aaa")
        model.references.append(
            model.ifc.createIfcDocumentReference(
                Location=plan, Description="DRAWING", ReferencedDocument=model.sheet
            )
        )
        self._layout(model, [(plan, 5000)])

        assert len(subject.restore_unplaced_references(model.sheet)) == 1
        assert built == [("add_drawing", "PLAN.svg")]

    def test_one_never_generated_is_reported_not_placed(self, tmp_path, monkeypatch, built):
        # Its file is what the group would place, so a group pointing at nothing
        # is worse than saying why.
        model = SheetOnDisk(tmp_path, monkeypatch)
        missing = str(model.drawings / "NOT GENERATED.svg")
        model.references.append(
            model.ifc.createIfcDocumentReference(
                Location=missing, Description="DRAWING", ReferencedDocument=model.sheet
            )
        )
        self._layout(model, [])

        restored = subject.restore_unplaced_references(model.sheet)

        assert built == []
        assert "has not been generated" in restored[0]

    def test_a_file_nothing_owns_is_reported(self, tmp_path, monkeypatch):
        monkeypatch.setattr(subject, "owner_of_placed_file", classmethod(lambda cls, uri: None))
        model = SheetOnDisk(tmp_path, monkeypatch)
        model.add_drawing("ORPHAN", "0aaa")
        self._layout(model, [])

        restored = subject.restore_unplaced_references(model.sheet)

        assert "nothing in it owns that file" in restored[0]

    def test_it_finds_the_drawing_a_file_belongs_to(self, tmp_path, monkeypatch):
        # Not stubbed here: this is the lookup the fixture above stands in for.
        model = SheetOnDisk(tmp_path, monkeypatch)
        plan = model.add_drawing("PLAN", "0aaa")
        drawing_reference = model.references[-1]
        annotation = model.ifc.createIfcAnnotation(
            GlobalId="0abcdefghijklmnopqrstu", ObjectType="DRAWING", Name="PLAN"
        )
        monkeypatch.setattr(
            subject, "get_drawing_document", staticmethod(lambda d: drawing_reference)
        )

        assert subject.owner_of_placed_file(plan) == ("drawing", annotation)

    def test_it_finds_the_schedule_a_rendered_svg_belongs_to(self, tmp_path, monkeypatch):
        # The model stores the spreadsheet; the sheet references the SVG beside it.
        model = SheetOnDisk(tmp_path, monkeypatch)
        schedule = model.ifc.createIfcDocumentInformation(
            Identification="X1", Name="DOOR SCHEDULE", Scope="SCHEDULE"
        )
        spreadsheet = model.ifc.createIfcDocumentReference(
            Location=str(model.drawings / "DOOR SCHEDULE.ods"), ReferencedDocument=schedule
        )
        monkeypatch.setattr(
            subject,
            "get_document_references",
            staticmethod(
                lambda info: model.references if info == model.sheet else [spreadsheet]
            ),
        )
        monkeypatch.setattr(subject, "get_drawing_document", staticmethod(lambda d: None))

        found = subject.owner_of_placed_file(str(model.drawings / "DOOR SCHEDULE.svg"))
        assert found == ("schedule", schedule)

    def test_it_answers_none_for_a_file_nothing_owns(self, tmp_path, monkeypatch):
        model = SheetOnDisk(tmp_path, monkeypatch)
        monkeypatch.setattr(subject, "get_drawing_document", staticmethod(lambda d: None))

        assert subject.owner_of_placed_file(str(model.drawings / "NOBODY.svg")) is None

    def test_the_titleblock_and_layout_are_not_drawings(self, tmp_path, monkeypatch, built):
        # They are references on the sheet too, and neither is placed as a group
        # this way - asking for them back would add junk to every layout.
        model = SheetOnDisk(tmp_path, monkeypatch)
        for description in ("TITLEBLOCK", "SHEET", "RASTER"):
            model.references.append(
                model.ifc.createIfcDocumentReference(
                    Location=str(model.layouts / f"{description}.svg"),
                    Description=description,
                    ReferencedDocument=model.sheet,
                )
            )
        self._layout(model, [])

        assert subject.restore_unplaced_references(model.sheet) == []
        assert built == []

