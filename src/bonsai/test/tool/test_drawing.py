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

import json
import os
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any, Union
from unittest.mock import MagicMock

import bpy
import ifcopenshell
import ifcopenshell.api.drawing
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.guid
import ifcopenshell.util.element
import ifcopenshell.util.representation
import mathutils
import numpy as np
import pytest
from ifcopenshell.util.shape_builder import ShapeBuilder
from mathutils import Vector

import bonsai.bim.module.drawing.decoration
import bonsai.core.drawing
import bonsai.core.geometry
import bonsai.core.tool
import bonsai.tool as tool
from bonsai.bim.module.drawing.data import DecoratorData
from bonsai.bim.module.drawing.decoration import BaseDecorator, CutDecorator, DecorationsHandler
from bonsai.bim.module.drawing.operator import ActivateDrawing, ActivateModel
from bonsai.bim.module.drawing.ui import draw_viewport_lock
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


class TestGetViewportDrawing(NewFile):
    def create_drawing(self) -> tuple[ifcopenshell.entity_instance, bpy.types.Object]:
        camera = subject.create_camera("Camera", mathutils.Matrix(), "ORTHOGRAPHIC", "PLAN_VIEW")
        drawing = tool.Ifc.get().createIfcAnnotation(ObjectType="DRAWING")
        tool.Ifc.link(drawing, camera)
        return drawing, camera

    def test_run(self):
        tool.Ifc.set(ifcopenshell.file())
        drawing, camera = self.create_drawing()
        locked_drawing, locked_camera = self.create_drawing()
        space = tool.Blender.get_view3d_space()
        space.region_3d.view_perspective = "CAMERA"
        bpy.context.scene.camera = None
        assert subject.get_viewport_drawing(space) is None
        bpy.context.scene.camera = camera
        assert subject.get_viewport_drawing(space) == drawing

        space.use_local_camera = True
        space.camera = locked_camera
        assert subject.get_viewport_drawing(space) == locked_drawing

        space.region_3d.view_perspective = "PERSP"
        assert subject.get_viewport_drawing(space) is None

    def test_cameras_that_do_not_belong_to_a_drawing(self):
        tool.Ifc.set(ifcopenshell.file())
        drawing, camera = self.create_drawing()
        assert subject.get_camera_drawing(camera) == drawing
        # It still has the same IFC id, like cameras of a project that was loaded again.
        assert subject.get_camera_drawing(camera.copy()) is None
        for ifc_class, object_type in (("IfcAnnotation", "TEXT"), ("IfcWall", "DRAWING")):
            camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
            tool.Ifc.link(tool.Ifc.get().create_entity(ifc_class, ObjectType=object_type), camera)
            assert subject.get_camera_drawing(camera) is None

    def test_local_camera_that_is_not_a_drawing(self):
        tool.Ifc.set(ifcopenshell.file())
        _, bpy.context.scene.camera = self.create_drawing()
        space = tool.Blender.get_view3d_space()
        space.region_3d.view_perspective = "CAMERA"
        space.use_local_camera = True
        space.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        assert subject.get_viewport_drawing(space) is None


class TestGetDrawingSpace(NewFile):
    def test_run(self):
        drawing = ifcopenshell.file().createIfcAnnotation(ObjectType="DRAWING")
        for _ in range(2):
            with bpy.context.temp_override(**tool.Blender.get_viewport_context()):
                bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        spaces = tool.Blender.get_viewport_spaces()
        assert subject.get_drawing_space(drawing) == spaces[0]
        # Viewports that already follow drawings are preferred.
        spaces[1].region_3d.view_perspective = spaces[2].region_3d.view_perspective = "CAMERA"
        assert subject.get_drawing_space(drawing) == spaces[1]
        assert subject.get_drawing_space(drawing, excluded_space=spaces[1]) == spaces[2]
        spaces[1].use_local_camera = True
        assert subject.get_drawing_space(drawing) == spaces[2]
        spaces[2].use_local_camera = True
        assert subject.get_drawing_space(drawing) == spaces[0]
        assert subject.get_drawing_space(drawing, excluded_space=spaces[0]) is None
        spaces[0].use_local_camera = True
        assert subject.get_drawing_space(drawing) is None
        assert all(subject.is_viewport_locked(space) for space in spaces)

    def test_the_only_viewport_is_never_locked(self):
        space = tool.Blender.get_view3d_space()
        space.use_local_camera = True
        assert not subject.is_viewport_locked(space)
        drawing = ifcopenshell.file().createIfcAnnotation(ObjectType="DRAWING")
        assert subject.get_drawing_space(drawing) == space
        assert subject.get_drawing_space(drawing, excluded_space=space) is None


class TestIsolateViewports(NewFile):
    def setup_drawings(self, viewports: int = 2, model_viewports: tuple[int, ...] = ()) -> None:
        """Create drawings A, B and C, 100 m apart. Each has its own wall and annotation, the slab is in all of them.

        All viewports look through a camera, except for the ones that display the model.
        """
        bpy.ops.bim.create_project()
        tool.Project.save_test_project()
        ifc_file = tool.Ifc.get()
        storey = ifc_file.by_type("IfcBuildingStorey")[0]
        self.drawings: dict[str, ifcopenshell.entity_instance] = {}
        self.names: dict[bpy.types.Object, str] = {self.add_cube("IfcSlab", size=300, location=(100, 0, -150)): "Slab"}
        for i, name in enumerate("ABC"):
            self.names[self.add_cube("IfcWall", size=2, location=(100 * i, 0, 1))] = f"Wall {name}"
            bpy.context.scene.cursor.location = (100 * i, 0, 0)
            annotations = set(ifc_file.by_type("IfcAnnotation"))
            bonsai.core.drawing.add_drawing(
                tool.Ifc, tool.Collector, tool.Drawing, target_view="PLAN_VIEW", location_hint=storey.id()
            )
            drawing = (set(ifc_file.by_type("IfcAnnotation")) - annotations).pop()
            text = bonsai.core.drawing.add_annotation(
                tool.Ifc, tool.Collector, tool.Drawing, drawing=drawing, object_type="TEXT", relating_type=None
            )
            self.names[tool.Ifc.get_object(drawing)] = f"Camera {name}"
            self.names[text] = f"Text {name}"
            self.drawings[name] = drawing
        for _ in range(viewports - 1):
            with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
                bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        assert len(tool.Blender.get_viewport_contexts()) == viewports
        bpy.ops.bim.activate_model()
        for i, space in enumerate(self.get_spaces()):
            space.region_3d.view_perspective = "PERSP" if i in model_viewports else "CAMERA"

    def add_door(self, context: Union[ifcopenshell.entity_instance, None] = None) -> bpy.types.Object:
        """Add a door to the drawing A, which has different shapes in the model and in plans."""
        ifc_file = tool.Ifc.get()
        door = self.add_cube("IfcDoor", size=1, location=(5, 0, 0.5))
        context = context or ifcopenshell.util.representation.get_context(ifc_file, "Plan", "Body", "PLAN_VIEW")
        representation = ifcopenshell.api.geometry.add_door_representation(ifc_file, context=context)
        ifcopenshell.api.geometry.assign_representation(
            ifc_file, product=tool.Ifc.get_entity(door), representation=representation
        )
        return door

    def edit_door(self, door: bpy.types.Object, width: float) -> int:
        """Change shapes of the door in the same order as Bonsai does it, 3D shape is displayed in the end.

        :return: Number of vertices of the 3D shape.
        """
        ifc_file = tool.Ifc.get()
        for context_type, target_view in (("Model", "MODEL_VIEW"), ("Plan", "PLAN_VIEW")):
            context = ifcopenshell.util.representation.get_context(ifc_file, context_type, "Body", target_view)
            representation = ifcopenshell.api.geometry.add_door_representation(
                ifc_file, context=context, overall_width=width
            )
            tool.Model.replace_object_ifc_representation(context, door, representation)
        body = ifcopenshell.util.representation.get_representation(
            tool.Ifc.get_entity(door), "Model", "Body", "MODEL_VIEW"
        )
        bonsai.core.geometry.switch_representation(tool.Ifc, tool.Geometry, obj=door, representation=body)
        return len(door.data.vertices)

    def add_section(self) -> None:
        """Add a drawing that displays the same objects as the drawing A."""
        annotations = set(tool.Ifc.get().by_type("IfcAnnotation"))
        bpy.context.scene.cursor.location = (0, 0, 1)
        bonsai.core.drawing.add_drawing(
            tool.Ifc, tool.Collector, tool.Drawing, target_view="SECTION_VIEW", location_hint="NORTH"
        )
        self.drawings["SECTION"] = (set(tool.Ifc.get().by_type("IfcAnnotation")) - annotations).pop()

    def get_displayed_doors(self) -> list[bpy.types.Object]:
        """Get an object displayed as the door for each viewport."""
        doors = []
        bpy.context.view_layer.update()
        for space in self.get_spaces():
            (door,) = [
                obj
                for obj in bpy.context.view_layer.objects
                if "IfcDoor" in obj.name and obj.visible_get(viewport=space) and obj.matrix_world.to_scale().length
            ]
            doors.append(door)
        return doors

    def add_cube(self, ifc_class: str, size: float, location: tuple[float, float, float]) -> bpy.types.Object:
        bpy.ops.mesh.primitive_cube_add(size=size, location=location)
        bpy.ops.bim.assign_class(ifc_class=ifc_class, predefined_type="NOTDEFINED", userdefined_type="")
        return bpy.context.active_object

    def activate(self, name: str, keep_viewport: bool = False) -> None:
        bpy.ops.bim.activate_drawing(drawing=self.drawings[name].id(), should_view_from_camera=not keep_viewport)

    def get_spaces(self) -> list[bpy.types.SpaceView3D]:
        return tool.Blender.get_viewport_spaces()

    def get_displayed(self) -> list[tuple[str, set[str]]]:
        """Camera and visible objects for each viewport."""
        return [
            (self.names[s.camera], {name for obj, name in self.names.items() if obj.visible_get(viewport=s)})
            for s in self.get_spaces()
        ]

    def get_displayed_shapes(self) -> list[dict[str, Union[int, None]]]:
        """Names and numbers of vertices of all visible objects for each viewport."""
        bpy.context.view_layer.update()
        objs = bpy.context.view_layer.objects
        return [
            {
                obj.name: len(obj.data.vertices) if obj.type == "MESH" else None
                for obj in objs
                if obj.visible_get(viewport=space)
            }
            for space in self.get_spaces()
        ]

    def toggle_lock(self, viewport: int = 0) -> None:
        """The same as clicking the button in the header of the viewport."""
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[viewport]):
            bpy.ops.bim.toggle_viewport_lock()

    def redraw(self) -> None:
        """Viewports are not drawn in background mode and timers don't run by themselves."""
        for is_updated in (False, True):
            for viewport in tool.Blender.get_viewport_contexts():
                with bpy.context.temp_override(**viewport):
                    subject.check_drawn_viewport()
            if bpy.app.timers.is_registered(subject.sync_drawn_viewports):
                bpy.app.timers.unregister(subject.sync_drawn_viewports)
                assert not is_updated, "Viewports would be updated again and again."
                subject.sync_drawn_viewports()

    def toggle_maximized(self, viewport: int = 0) -> None:
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[viewport]):
            bpy.ops.screen.screen_full_area()

    def run_and_push_undo(self, operator: Callable[[], object]) -> None:
        operator()
        bpy.ops.ed.undo_push(message="Test")

    def run_undo(self, operator: Callable[[], object]) -> None:
        """Undo and redo replace all objects."""
        names = {obj.name: name for obj, name in self.names.items()}
        operator()
        self.names = {obj: names[obj.name] for obj in bpy.data.objects if obj.name in names}

    def drawing(self, name: str) -> tuple[str, set[str]]:
        return (f"Camera {name}", {f"Camera {name}", f"Text {name}", f"Wall {name}", "Slab"})

    def model(self, active_drawing: str) -> tuple[str, set[str]]:
        return (f"Camera {active_drawing}", {"Wall A", "Wall B", "Wall C", "Slab"})

    def assert_only_drawing_is_visible(self, name: str) -> None:
        assert self.get_displayed() == [self.drawing(name)] * len(self.get_spaces())
        assert {n for obj, n in self.names.items() if obj.visible_get()} == self.drawing(name)[1]
        assert not any(space.local_view for space in self.get_spaces())

    def test_get_drawing_objects(self, monkeypatch):
        self.setup_drawings()
        visible, hidden = (bpy.data.objects.new("Not IFC", None) for _ in range(2))
        for obj in (visible, hidden):
            bpy.context.scene.collection.objects.link(obj)
        hidden.hide_set(True)
        for name in "ABC":
            objs = subject.get_drawing_objects(self.drawings[name])
            assert {self.names[obj] for obj in objs if obj in self.names} == self.drawing(name)[1]
            assert visible in objs and hidden not in objs
            assert tool.Ifc.get_object(tool.Ifc.get().by_type("IfcProject")[0]) not in objs
        # The same ones that are displayed after activating the drawing, even if nothing else belongs to it.
        wall = next(obj for obj, name in self.names.items() if name == "Wall C")
        monkeypatch.setattr(subject, "get_drawing_elements", lambda _: set())
        monkeypatch.setattr(subject, "get_drawing_spaces", lambda _: {tool.Ifc.get_entity(wall)})
        objs = subject.get_drawing_objects(self.drawings["A"])
        assert {self.names[obj] for obj in objs if obj in self.names} == {"Camera A", "Wall C"}

    def test_isolated_viewports_are_converted_to_blender(self):
        self.setup_drawings(model_viewports=(1,))
        self.add_door()
        self.activate("A")
        assert subject.get_viewport_copies()
        bpy.ops.bim.convert_to_blender()
        assert not subject.get_document_props().viewport_copies
        assert not any(space.local_view for space in self.get_spaces())

    def test_get_drawing_objects_with_linked_projects(self, monkeypatch):
        self.setup_drawings()
        links = []
        for _ in range(2):
            document = tool.Ifc.get().createIfcDocumentInformation()
            obj = bpy.data.objects.new("Link", None)
            bpy.context.scene.collection.objects.link(obj)
            tool.Ifc.link(document, obj)
            links.append((MagicMock(ifc_definition_id=document.id()), obj))
        bpy.context.view_layer.update()
        (link, obj), (_, excluded_obj) = links
        props = MagicMock()
        props.get_loaded_links_for_drawings.return_value = [link]
        monkeypatch.setattr(tool.Project, "get_project_props", lambda: props)
        objs = subject.get_drawing_objects(self.drawings["A"])
        assert obj in objs and excluded_obj not in objs

    def get_locks(self) -> list[bool]:
        return [space.use_local_camera for space in self.get_spaces()]

    def get_perspectives(self) -> list[str]:
        return [space.region_3d.view_perspective for space in self.get_spaces()]

    def test_locked_viewport_keeps_its_drawing(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        assert self.get_displayed() == [self.drawing("A")] * 2
        for name in "BCA":
            self.activate(name)
            assert self.get_displayed() == [self.drawing("A"), self.drawing(name)]
        self.activate("B")
        self.toggle_lock()
        self.assert_only_drawing_is_visible("B")
        assert self.get_locks() == [False, False]

    def test_locked_viewport_is_refreshed_by_its_drawing(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        wall = next(obj for obj, name in self.names.items() if name == "Wall A")
        wall.local_view_set(self.get_spaces()[0], False)
        # The model isn't replaced, since the drawing is already displayed. Some operators activate it again too.
        for keep_viewport in (False, True):
            self.activate("A", keep_viewport)
            assert self.get_displayed() == [self.drawing("A"), self.model("A")]
            assert self.get_locks() == [True, False] and self.get_perspectives() == ["CAMERA", "PERSP"]
        self.activate("B")
        assert self.get_displayed() == [self.drawing("A"), self.drawing("B")]

    def test_annotations_are_not_added_to_drawings_of_other_viewports(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")

        def count_annotations() -> dict[str, int]:
            groups = {name: subject.get_drawing_group(drawing) for name, drawing in self.drawings.items()}
            return {name: len(subject.get_group_elements(group)) for name, group in groups.items()}

        annotations = count_annotations()
        viewport, model_viewport, active_viewport = tool.Blender.get_viewport_contexts()
        next(obj for obj, name in self.names.items() if name == "Wall A").select_set(True)
        subject.get_annotation_props().object_type = "TEXT"
        with bpy.context.temp_override(**viewport):
            for operator, properties in (
                (bpy.ops.bim.add_annotation, {}),
                (bpy.ops.bim.annotation_hotkey, {"hotkey": "S_A"}),
                (bpy.ops.bim.annotation_hotkey, {"hotkey": "S_T"}),
            ):
                with pytest.raises(RuntimeError, match="^Error: Activate the drawing of this viewport"):
                    operator(**properties)
            bpy.ops.bim.annotation_hotkey(hotkey="S_G")  # It only adjusts existing annotations.
        assert count_annotations() == annotations
        for viewport_ in ({"area": None}, model_viewport, active_viewport):
            with bpy.context.temp_override(**viewport_):
                bpy.ops.bim.add_annotation()
            annotations["B"] += 1
            assert count_annotations() == annotations
        # It can be annotated after activating its drawing.
        self.activate("A")
        with bpy.context.temp_override(**viewport):
            bpy.ops.bim.add_annotation()
            bpy.ops.bim.annotation_hotkey(hotkey="S_A")
        annotations["A"] += 2
        assert count_annotations() == annotations
        text = bpy.context.view_layer.objects.active
        assert [text.visible_get(viewport=space) for space in self.get_spaces()] == [True, False, True]

    def test_viewports_that_left_the_camera_still_display_drawings(self):
        self.setup_drawings(viewports=3, model_viewports=(0,))
        self.activate("A")
        spaces = self.get_spaces()
        spaces[1].region_3d.view_perspective = spaces[2].region_3d.view_perspective = "PERSP"
        # They are preferred to the model, only the first one looks through the camera again.
        self.activate("B")
        assert self.get_displayed() == [self.model("B"), self.drawing("B"), self.drawing("B")]
        assert self.get_perspectives() == ["PERSP", "CAMERA", "PERSP"]
        self.toggle_lock(2)
        self.activate("C")
        assert [objs for _, objs in self.get_displayed()] == [
            self.model("C")[1],
            self.drawing("C")[1],
            self.drawing("B")[1],
        ]
        bpy.ops.bim.activate_model()
        self.toggle_lock(2)
        assert self.get_displayed() == [self.model("C")] * 3

    def test_quick_preview_does_not_change_objects(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("B")
        self.toggle_lock()
        self.activate("A")
        self.get_spaces()[2].region_3d.view_perspective = "PERSP"
        bpy.ops.bim.activate_drawing(drawing=self.drawings["C"].id(), use_quick_preview=True)
        assert self.get_perspectives() == ["CAMERA", "CAMERA", "PERSP"]
        camera = bpy.context.scene.camera
        assert camera.location == tool.Ifc.get_object(self.drawings["C"]).location and camera not in self.names
        self.names[camera] = "Preview"
        displayed = [self.drawing("B"), ("Preview", self.model("A")[1]), ("Preview", self.drawing("A")[1])]
        assert self.get_displayed() == displayed

    def test_model_is_displayed_after_undo_and_redo(self):
        self.setup_drawings()
        self.activate("A")
        self.run_and_push_undo(bpy.ops.bim.activate_model)
        self.toggle_lock()
        self.run_and_push_undo(lambda: self.activate("B"))
        displayed = [("Camera A", self.model("A")[1]), self.drawing("B")]
        assert self.get_displayed() == displayed
        for operator in (bpy.ops.ed.undo, bpy.ops.ed.redo):
            self.run_undo(operator)
        assert self.get_displayed() == displayed

    def test_new_drawings_do_not_replace_the_model(self):
        self.setup_drawings(viewports=3)
        self.activate("B")
        self.toggle_lock(1)
        self.activate("A")
        bpy.ops.bim.activate_model()
        self.add_section()
        self.toggle_lock(1)
        assert self.get_displayed() == [self.model("A")] * 3

    def test_locked_viewport_keeps_the_model(self, capfd):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_lock(1)
        capfd.readouterr()
        self.activate("B", keep_viewport=True)
        assert "the previous drawing is replaced" in "".join(capfd.readouterr())
        # The first viewport only keeps its position, it isn't locked.
        assert self.get_displayed() == [("Camera A", self.drawing("B")[1]), self.model("A")]
        self.activate("C")
        assert self.get_displayed() == [self.drawing("C"), self.model("A")]
        assert self.get_locks() == [False, True] and self.get_perspectives() == ["CAMERA", "PERSP"]

    def test_drawing_replaces_the_model_if_other_viewports_are_locked(self):
        self.setup_drawings(viewports=3, model_viewports=(1, 2))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        assert self.get_displayed() == [self.drawing("A"), self.drawing("B"), self.model("B")]
        assert self.get_perspectives() == ["CAMERA", "CAMERA", "PERSP"]

    def test_nothing_changes_if_all_viewports_are_locked(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.toggle_lock(1)
        displayed = [self.drawing("A"), self.drawing("B")]

        def click(operator_class: type[bpy.types.Operator], name: str = "C") -> bool:
            """Operators are never invoked in background mode.

            :return: Whether something is going to be activated.
            """
            operator = MagicMock(drawing=self.drawings[name].id())
            operator_class.invoke(operator, bpy.context, MagicMock(shift=False, ctrl=False))
            assert operator.report.called != operator.execute.called
            return operator.execute.called

        assert not click(ActivateDrawing) and not click(ActivateModel)
        assert click(ActivateDrawing, "A")  # It only becomes the active one.
        # Other operators may activate a drawing anyway, it's displayed after unlocking a viewport.
        overlays = [space.overlay for space in self.get_spaces()]
        for overlay in overlays:
            overlay.show_relationship_lines = False
        bpy.context.scene.render.film_transparent = True
        self.activate("C")
        assert self.get_displayed() == displayed and self.get_locks() == [True, True]
        # Only settings of the scene are changed by its style.
        assert not any(overlay.show_relationship_lines for overlay in overlays)
        assert not bpy.context.scene.render.film_transparent
        self.toggle_lock()
        assert self.get_displayed() == [self.drawing("C"), self.drawing("B")]
        assert click(ActivateDrawing) and click(ActivateModel)
        # The model can be activated without any viewports too.
        self.toggle_lock()
        for viewport in tool.Blender.get_viewport_contexts():
            viewport["area"].type = "CONSOLE"
        assert click(ActivateModel)

    def test_locked_viewports_do_not_move(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.get_spaces()[0].region_3d.view_perspective = "PERSP"
        bpy.ops.bim.activate_model()
        self.toggle_lock(1)
        self.activate("B")
        assert [objs for _, objs in self.get_displayed()] == [self.drawing("A")[1], self.model("B")[1]]
        assert self.get_perspectives() == ["PERSP", "PERSP"]

    def test_all_viewports_are_locked_to_the_same_drawing(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.toggle_lock(1)
        bpy.ops.bim.activate_model()
        assert self.get_displayed() == [self.drawing("A")] * 2
        assert [subject.get_displayed_drawing_id(s) for s in self.get_spaces()] == [self.drawings["A"].id()] * 2
        self.toggle_lock()
        assert self.get_displayed() == [self.model("A"), self.drawing("A")]

    def test_viewports_are_isolated_only_if_it_is_necessary(self, monkeypatch):
        self.setup_drawings(viewports=1)
        isolate_viewports = MagicMock()
        monkeypatch.setattr(subject, "isolate_viewports", isolate_viewports)
        self.activate("A")
        self.activate("B", keep_viewport=True)
        bpy.ops.bim.activate_drawing(drawing=self.drawings["C"].id(), use_quick_preview=True)
        self.activate("A")
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        self.activate("B")
        assert self.get_displayed() == [self.drawing("B")] * 2
        bpy.ops.bim.activate_model()
        isolate_viewports.assert_not_called()

    def test_viewports_that_display_different_objects_of_the_same_drawing(self):
        self.setup_drawings()
        self.activate("A")
        shapes = subject.get_displayed_shapes()
        wall = next(obj for obj, name in self.names.items() if name == "Wall A")
        contents = [
            subject.ViewportContent(self.drawings["A"].id(), shapes_)
            for shapes_ in (shapes, {name: data for name, data in shapes.items() if name != wall.name})
        ]
        subject.isolate_viewports(dict(zip(self.get_spaces(), contents)), {"Text A"})
        camera, objs = self.drawing("A")
        assert self.get_displayed() == [(camera, objs), (camera, objs - {"Wall A"})]

    def test_the_only_viewport_ignores_its_lock(self, capfd):
        self.setup_drawings(viewports=1)
        self.activate("A")
        capfd.readouterr()
        self.activate("B", keep_viewport=True)
        assert "the previous drawing is replaced" not in "".join(capfd.readouterr())
        assert self.get_locks() == [True] and not subject.is_viewport_locked(self.get_spaces()[0])
        self.activate("C")
        assert self.get_displayed() == [self.drawing("C")] and self.get_locks() == [False]
        # It isn't looking through a camera, so there's nothing to keep.
        self.get_spaces()[0].region_3d.view_perspective = "PERSP"
        self.activate("B", keep_viewport=True)
        assert self.get_perspectives() == ["PERSP"] and self.get_locks() == [False]

    def test_viewport_opened_next_to_the_only_one(self):
        self.setup_drawings(viewports=1)
        self.activate("A")
        self.activate("B", keep_viewport=True)
        displayed = ("Camera A", self.drawing("B")[1])
        assert self.get_displayed() == [displayed]
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        self.redraw()
        # The new one looks through the same local camera, but it's still possible to activate other drawings.
        assert self.get_displayed() == [displayed, self.drawing("A")]
        self.activate("C")
        self.redraw()
        assert self.get_displayed() == [self.drawing("C"), self.drawing("A")]
        # The camera that was kept before can be used to lock the viewport.
        self.activate("A")
        self.toggle_lock()
        assert subject.is_viewport_locked(self.get_spaces()[0])

    def test_previous_drawing_is_kept_by_locking_its_viewport(self):
        self.setup_drawings(viewports=3, model_viewports=(0,))
        self.activate("A")
        for name, displayed, locks in (
            # It's displayed already.
            ("A", [self.model("A"), self.drawing("A"), self.drawing("A")], [False, False, False]),
            ("B", [self.model("B"), self.drawing("A"), self.drawing("B")], [False, True, False]),
            ("C", [self.drawing("C"), self.drawing("A"), self.drawing("B")], [False, True, True]),
            # There's already a viewport for it.
            ("A", [self.drawing("C"), self.drawing("A"), self.drawing("B")], [True, True, True]),
        ):
            self.activate(name, keep_viewport=True)
            assert self.get_displayed() == displayed
            assert self.get_locks() == locks
            assert bpy.context.scene.camera == tool.Ifc.get_object(self.drawings[name])

    def test_previous_drawing_is_kept_after_leaving_its_camera(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.get_spaces()[0].region_3d.view_perspective = "PERSP"
        self.activate("B", keep_viewport=True)
        assert [objs for _, objs in self.get_displayed()] == [self.drawing("A")[1], self.drawing("B")[1]]
        assert self.get_locks() == [True, False] and self.get_perspectives() == ["PERSP", "CAMERA"]

    def test_model_is_replaced_in_a_viewport_that_keeps_its_camera(self, capfd):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        bpy.ops.bim.activate_model()
        capfd.readouterr()
        self.activate("B", keep_viewport=True)
        assert "the previous drawing is replaced" not in "".join(capfd.readouterr())
        displayed = [("Camera A", self.drawing("B")[1]), self.model("B"), self.drawing("B")]
        assert self.get_displayed() == displayed
        self.redraw()
        assert self.get_displayed() == displayed
        self.activate("C")
        assert self.get_displayed() == [self.drawing("C"), self.model("C"), self.drawing("C")]

    def test_drawing_is_activated_without_looking_through_its_camera(self):
        self.setup_drawings(model_viewports=(0, 1))
        self.activate("A", keep_viewport=True)
        assert self.get_perspectives() == ["PERSP"] * 2 and self.get_locks() == [False] * 2
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]

    def test_filters_of_locked_drawings_are_edited(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("B")
        self.activate("A", keep_viewport=True)
        self.toggle_lock(2)
        camera, objs = self.drawing("A")
        displayed = [self.drawing("B"), self.model("A"), (camera, objs - {"Wall A"})]
        for is_model_locked in (False, True):
            if is_model_locked:
                self.toggle_lock(1)
            bpy.ops.bim.enable_editing_element_filter(filter_mode="EXCLUDE")
            tool.Search.import_filter_query("IfcWall", tool.Search.get_filter_groups("drawing_exclude"))
            bpy.ops.bim.edit_element_filter(filter_mode="EXCLUDE")
            assert self.get_displayed() == displayed
            assert self.get_locks() == [True, is_model_locked, True]

    def test_model_is_activated_while_viewports_are_locked_to_drawings(self):
        self.setup_drawings()
        door = self.add_door()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.toggle_lock(1)
        bpy.ops.bim.activate_model()
        assert self.get_displayed() == [self.drawing("A"), self.drawing("B")]
        # Nothing displays the model yet, so it's activated again for the unlocked viewport.
        self.toggle_lock()
        assert self.get_displayed() == [self.model("B"), self.drawing("B")]
        assert self.get_displayed_shapes()[0][door.name] == 8

    def test_lock_button(self, monkeypatch):
        def get_buttons() -> list[tuple[str, str, bool]]:
            """Get names, icons and states of the buttons for each viewport, if there are any."""
            buttons = []
            for viewport in tool.Blender.get_viewport_contexts():
                header = MagicMock()
                with bpy.context.temp_override(**viewport):
                    draw_viewport_lock(header, bpy.context)
                buttons.extend(tuple(call.kwargs.values()) for call in header.layout.operator.call_args_list)
            return buttons

        self.setup_drawings(viewports=1)
        self.activate("A")
        assert get_buttons() == []  # Activated drawings have nowhere else to go.
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            assert not bpy.ops.bim.toggle_viewport_lock.poll()
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        with bpy.context.temp_override(area=None):
            assert not bpy.ops.bim.toggle_viewport_lock.poll()
        assert get_buttons() == [("", "UNLOCKED", False)] * 2
        self.toggle_lock()
        assert get_buttons() == [(self.drawings["A"].Name, "LOCKED", True), ("", "UNLOCKED", False)]
        # User may leave the camera, it's still the same drawing.
        self.get_spaces()[0].region_3d.view_perspective = "PERSP"
        bpy.ops.bim.activate_model()
        self.toggle_lock(1)
        assert get_buttons() == [(self.drawings["A"].Name, "LOCKED", True), ("", "LOCKED", True)]
        # There's no other viewport, so ALT+click only keeps the camera of the previous drawing.
        self.toggle_lock(1)
        self.activate("B")
        self.toggle_maximized(1)
        self.activate("C", keep_viewport=True)
        self.toggle_maximized()
        assert self.get_displayed()[1] == ("Camera B", self.drawing("C")[1])
        assert get_buttons() == [(self.drawings["A"].Name, "LOCKED", True), ("", "UNLOCKED", False)]
        self.toggle_lock(1)
        assert self.get_displayed()[1] == self.drawing("C")
        assert get_buttons() == [(self.drawings[name].Name, "LOCKED", True) for name in "AC"]
        # There's nothing to lock without drawings, but viewports can still be unlocked.
        self.toggle_lock(1)
        bpy.context.scene.camera = None
        self.drawings["A"].Name = None
        assert get_buttons() == [("Unnamed", "LOCKED", True)]
        monkeypatch.setattr(tool.Ifc, "get", lambda: None)
        assert get_buttons() == []

    def test_locked_drawings_are_kept_when_the_model_is_activated(self):
        self.setup_drawings(viewports=3, model_viewports=(2,))
        door = self.add_door()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        bpy.ops.bim.activate_model()
        assert self.get_displayed() == [self.drawing("A"), self.model("B"), self.model("B")]
        doors = self.get_displayed_doors()
        assert doors[0] != door and len(doors[0].data.vertices) != 8
        assert doors[1:] == [door, door] and len(door.data.vertices) == 8
        self.redraw()
        self.activate("C")
        assert self.get_displayed() == [self.drawing("A"), self.drawing("C"), self.model("C")]
        # The same if it was the last activated drawing.
        self.activate("A")
        bpy.ops.bim.activate_model()
        self.toggle_lock()
        assert self.get_displayed() == [self.model("A")] * 3
        self.activate("A")
        self.toggle_lock()
        self.activate("C")
        # Unlocked viewports follow the model in the same way as drawings.
        bpy.ops.bim.activate_model()
        self.toggle_lock()
        assert self.get_displayed() == [self.model("C")] * 3 and self.get_displayed_doors() == [door] * 3
        assert not any(space.local_view for space in self.get_spaces())

    def test_viewport_locked_to_another_drawing_by_hand(self):
        self.setup_drawings()
        self.activate("A")
        self.activate("B", keep_viewport=True)
        self.get_spaces()[0].camera = tool.Ifc.get_object(self.drawings["C"])
        self.activate("A")
        assert self.get_displayed() == [self.drawing("C"), self.drawing("A")]

    def test_viewport_that_already_is_in_local_view(self):
        self.setup_drawings()
        self.activate("A")
        viewport = tool.Blender.get_viewport_contexts()[1]
        tool.Blender.isolate_objects_in_viewport(viewport, {tool.Ifc.get_object(self.drawings["A"])})
        self.activate("B", keep_viewport=True)
        assert self.get_displayed() == [self.drawing("A"), self.drawing("B")]

    def test_unlocked_viewports_follow_other_cameras(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        displayed = [objs for _, objs in self.get_displayed()]
        camera = bpy.data.objects.new("Viewpoint", bpy.data.cameras.new("Viewpoint"))
        self.names[camera] = "Viewpoint"
        bpy.context.scene.collection.objects.link(camera)
        for obj in (camera, tool.Ifc.get_object(self.drawings["B"])):
            bpy.context.scene.camera = obj  # Blender ignores it in local views.
            subject.set_viewport_lock(self.get_spaces()[2], True)
            self.redraw()
            assert [space.camera for space in self.get_spaces()] == [tool.Ifc.get_object(self.drawings["A"]), obj, obj]
            subject.set_viewport_lock(self.get_spaces()[2], False)
            assert [objs - {"Viewpoint"} for _, objs in self.get_displayed()] == displayed
            assert all(space.local_view for space in self.get_spaces())

    def test_other_cameras_are_activated_while_viewports_are_isolated(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        displayed = [objs for _, objs in self.get_displayed()]
        camera = bpy.data.objects.new("Viewpoint", bpy.data.cameras.new("Viewpoint"))
        bpy.context.scene.collection.objects.link(camera)
        self.names[camera] = "Viewpoint"
        tool.Blender.activate_camera(camera)  # The same as in `bim.view_from_sun`.
        assert all(space.local_view for space in self.get_spaces())
        self.redraw()
        assert [space.camera for space in self.get_spaces()] == [
            tool.Ifc.get_object(self.drawings["A"]),
            camera,
            camera,
        ]
        assert [objs - {"Viewpoint"} for _, objs in self.get_displayed()] == displayed
        assert self.get_perspectives() == ["CAMERA", "PERSP", "CAMERA"]

    def test_viewport_locked_to_a_camera_without_a_drawing(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        camera = bpy.data.objects.new("Viewpoint", bpy.data.cameras.new("Viewpoint"))
        self.names[camera] = "Viewpoint"
        bpy.context.scene.collection.objects.link(camera)
        space = self.get_spaces()[0]
        space.use_local_camera = True
        space.camera = camera
        for activate in (lambda: None, lambda: self.activate("B"), lambda: self.activate("C")):
            activate()
            self.redraw()
            assert self.get_displayed()[0] == ("Viewpoint", self.drawing("A")[1] | {"Viewpoint"})

    def test_new_annotations_are_displayed_only_with_their_drawing(self):
        self.setup_drawings()
        self.add_section()
        self.activate("SECTION")
        annotations = set(tool.Ifc.get().by_type("IfcAnnotation"))
        # Activating the plan adds a reference to the section.
        self.activate("A", keep_viewport=True)
        text = bonsai.core.drawing.add_annotation(
            tool.Ifc, tool.Collector, tool.Drawing, drawing=self.drawings["A"], object_type="TEXT", relating_type=None
        )
        new_annotations = set(tool.Ifc.get().by_type("IfcAnnotation")) - annotations
        assert {e.ObjectType for e in new_annotations} == {"SECTION", "TEXT"} and tool.Ifc.get_entity(text)
        for annotation in new_annotations:
            obj = tool.Ifc.get_object(annotation)
            assert [obj.visible_get(viewport=space) for space in self.get_spaces()] == [False, True]
        self.add_section()
        camera = tool.Ifc.get_object(self.drawings["SECTION"])
        assert [camera.visible_get(viewport=space) for space in self.get_spaces()] == [False, True]

    def test_objects_added_by_user_are_displayed_in_all_viewports(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")

        def add_object(viewport: int) -> bpy.types.Object:
            with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[viewport]):
                bpy.ops.mesh.primitive_cube_add()
            bpy.context.view_layer.update()
            return bpy.context.view_layer.objects.active

        objs = [add_object(2)]
        self.toggle_maximized()
        objs.append(add_object(0))
        objs[1].select_set(False)
        self.toggle_maximized()
        self.redraw()
        assert all(obj.visible_get(viewport=space) for obj in objs for space in self.get_spaces())
        # Elements are still displayed only where they belong.
        wall = next(obj for obj, name in self.names.items() if name == "Wall B")
        wall.select_set(True)
        bpy.context.view_layer.update()
        assert self.get_displayed() == [self.drawing("A"), self.model("B"), self.drawing("B")]
        # User's own local views work as usual.
        self.toggle_lock()
        bpy.ops.bim.activate_model()
        for viewport in tool.Blender.get_viewport_contexts():
            tool.Blender.isolate_objects_in_viewport(viewport, {wall})
        obj = add_object(1)
        assert [obj.visible_get(viewport=space) for space in self.get_spaces()] == [False, True, False]

    def test_new_drawings_are_not_displayed_in_the_model(self):
        self.setup_drawings(model_viewports=(0,))
        self.add_section()
        camera = tool.Ifc.get_object(self.drawings["SECTION"])
        assert all(camera.visible_get(viewport=space) for space in self.get_spaces())
        self.activate("SECTION")
        assert [subject.get_displayed_camera(space) for space in self.get_spaces()] == [None, camera]
        assert self.get_created_drawing_walls("SECTION") == {"Wall A"}
        self.names[camera] = "Camera SECTION"
        assert self.get_displayed() == [self.model("SECTION"), ("Camera SECTION", {"Camera SECTION", "Wall A", "Slab"})]

    def test_viewports_that_look_through_the_same_camera_are_not_isolated(self):
        self.setup_drawings()
        for name in "ABA":
            self.activate(name)
            self.assert_only_drawing_is_visible(name)
        # Keeping position of a viewport that already displays the drawing.
        self.activate("A", keep_viewport=True)
        self.assert_only_drawing_is_visible("A")

    def test_the_only_viewport_always_displays_objects_of_the_active_drawing(self):
        self.setup_drawings(viewports=1)
        self.activate("A")
        self.activate("B", keep_viewport=True)
        assert self.get_displayed() == [("Camera A", self.drawing("B")[1])]
        assert not self.get_spaces()[0].local_view

    def test_model_viewport_is_not_affected_by_drawings(self):
        self.setup_drawings(model_viewports=(1,))
        spaces = self.get_spaces()
        next(obj for obj, name in self.names.items() if name == "Wall C").select_set(True)
        for i, name in enumerate("ABA"):
            region_3d = spaces[1].region_3d
            region_3d.view_location, region_3d.view_distance = (i, 2, 3), i + 5
            self.activate(name)
            assert region_3d.view_location[:] == (i, 2, 3) and region_3d.view_distance == i + 5
            assert self.get_displayed() == [self.drawing(name), self.model(name)]
            assert spaces[1].region_3d.view_perspective == "PERSP"
            assert [n for obj, n in self.names.items() if obj.select_get()] == ["Wall C"]
        bpy.ops.bim.activate_model()
        assert self.get_displayed() == [self.model("A")] * 2
        assert not any(space.local_view for space in spaces)

    def test_drawing_does_not_replace_the_model_in_the_first_viewport(self):
        self.setup_drawings(model_viewports=(0,))
        bpy.context.scene.camera = tool.Ifc.get_object(self.drawings["A"])
        model_space, space = self.get_spaces()
        model_space.overlay.show_relationship_lines = space.overlay.show_relationship_lines = False
        for name in "BCA":
            self.activate(name)
            assert self.get_displayed() == [self.model(name), self.drawing(name)]
            assert self.get_perspectives() == ["PERSP", "CAMERA"]
        # It's enabled by the default drawing style.
        assert not model_space.overlay.show_relationship_lines and space.overlay.show_relationship_lines

        bpy.ops.bim.activate_drawing(drawing=self.drawings["B"].id(), use_quick_preview=True)
        assert self.get_perspectives() == ["PERSP", "CAMERA"]
        displayed = [{n for obj, n in self.names.items() if obj.visible_get(viewport=s)} for s in self.get_spaces()]
        assert displayed == [self.model("A")[1], self.drawing("A")[1]]

    def test_drawing_style_affects_only_the_viewport_of_the_active_drawing(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        overlays = [space.overlay for space in self.get_spaces()]
        for overlay in overlays:
            overlay.show_relationship_lines = False
        self.activate("B")
        assert [overlay.show_relationship_lines for overlay in overlays] == [False, True]
        self.toggle_lock(1)
        assert subject.get_active_drawing_space() == self.get_spaces()[1]

    def test_viewport_of_the_active_drawing(self):
        self.setup_drawings(viewports=3, model_viewports=(0,))
        spaces = self.get_spaces()
        self.activate("A")
        self.toggle_lock(1)
        assert subject.get_active_drawing_space() == spaces[2]
        # Viewports in camera view are preferred, the same as for activated drawings.
        self.activate("B")
        self.toggle_lock(1)
        spaces[1].region_3d.view_perspective = "PERSP"
        assert self.get_displayed() == [self.model("B"), self.drawing("B"), self.drawing("B")]
        assert subject.get_active_drawing_space() == spaces[2]

    def test_objects_hidden_by_user_stay_hidden_in_the_model(self):
        self.setup_drawings(model_viewports=(1,))
        walls = {name: obj for obj, name in self.names.items()}
        for name in ("Wall A", "Wall C"):
            walls[name].hide_set(True)
        self.activate("A")
        assert self.get_displayed() == [self.drawing("A"), ("Camera A", {"Wall B", "Slab"})]
        walls["Wall C"].hide_set(False)
        assert self.get_displayed() == [self.drawing("A"), ("Camera A", {"Wall B", "Wall C", "Slab"})]

    def test_objects_hidden_by_user_stay_hidden_in_drawings(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.activate("B", keep_viewport=True)
        assert self.get_created_drawing_cuts("B") == 1
        walls = {name: obj for obj, name in self.names.items()}
        for name in ("Wall A", "Wall B"):
            walls[name].hide_set(True)

        def get_expected(name: str) -> list[tuple[str, set[str]]]:
            displayed = [self.drawing("A"), self.model(name), self.drawing(name)]
            return [(camera, objs - {"Wall A", "Wall B"}) for camera, objs in displayed]

        assert self.get_created_drawing_cuts("B") == 0
        assert self.get_displayed() == get_expected("B")
        self.activate("C")
        assert self.get_displayed() == get_expected("C")

    def test_unlocked_viewport_displays_the_same_as_other_ones(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        wall = next(obj for obj, name in self.names.items() if name == "Wall B")
        wall.local_view_set(self.get_spaces()[1], False)
        self.toggle_lock()
        camera, objs = self.drawing("B")
        assert self.get_displayed() == [(camera, objs - {"Wall B"})] * 2

    def test_objects_hidden_by_user_before_locking_stay_hidden(self):
        self.setup_drawings()
        self.activate("A")
        next(obj for obj, name in self.names.items() if name == "Wall A").hide_set(True)
        self.activate("B", keep_viewport=True)
        camera, objs = self.drawing("A")
        assert self.get_displayed() == [(camera, objs - {"Wall A"}), self.drawing("B")]

    def load_drawings(self) -> None:
        """Display drawings in the list and select one of them."""
        bpy.ops.bim.load_drawings()
        bpy.ops.bim.toggle_target_view(option="EXPAND", target_view="PLAN_VIEW")
        props = subject.get_document_props()
        props.active_drawing_index = next(i for i, item in enumerate(props.drawings) if item.is_drawing)

    def load_annotations(self, name: str) -> None:
        """Load annotations of the drawing, which doesn't have any objects yet, the same as after opening a project."""
        drawing = self.drawings[name]
        elements = subject.get_group_elements(subject.get_drawing_group(drawing))
        collection = subject.get_drawing_collection(drawing)
        for element in elements:
            obj = tool.Ifc.get_object(element)
            del self.names[obj]
            tool.Ifc.unlink(element=element)
            bpy.data.objects.remove(obj)
        bpy.data.collections.remove(collection)
        bpy.context.view_layer.update()

        self.load_drawings()
        for item in subject.get_document_props().drawings:
            item.is_selected = item.ifc_definition_id == drawing.id()
        bpy.ops.bim.activate_drawing(load_selected_annotations=True)
        for element in elements:
            self.names[tool.Ifc.get_object(element)] = f"{'Camera' if element == drawing else 'Text'} {name}"
        assert [name for obj, name in self.names.items() if obj.select_get()] == [f"Camera {name}"]

    def test_loaded_annotations_are_displayed_with_the_active_drawing(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.activate("B", keep_viewport=True)
        self.load_annotations("C")
        camera, objs = self.drawing("B")
        displayed = [self.drawing("A"), self.model("B"), (camera, objs | {"Camera C", "Text C"})]
        assert self.get_displayed() == displayed
        assert self.get_created_drawing_walls("B") == {"Wall B"} and self.get_displayed() == displayed

    def test_loaded_annotations_are_displayed_in_the_model(self):
        self.setup_drawings(model_viewports=(0, 1))
        bpy.context.scene.camera = tool.Ifc.get_object(self.drawings["A"])
        self.load_annotations("B")
        camera, objs = self.model("A")
        assert self.get_displayed() == [(camera, objs | {"Camera B", "Text B"})] * 2

    def test_loaded_annotations_are_displayed_in_the_model_next_to_locked_drawings(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        bpy.ops.bim.activate_model()
        self.load_annotations("B")
        camera, objs = self.model("A")
        assert self.get_displayed() == [self.drawing("A"), (camera, objs | {"Camera B", "Text B"})]

    def test_model_objects_that_can_not_be_selected(self):
        self.setup_drawings(model_viewports=(1,))
        bpy.ops.object.select_all(action="DESELECT")
        for obj, name in self.names.items():
            obj.hide_select = name in ("Slab", "Wall B")
        self.activate("A")
        camera, objs = self.drawing("A")
        # Activated drawings don't display objects that can't be selected, that's not about viewports.
        assert self.get_displayed() == [(camera, objs - {"Slab"}), self.model("A")]

    def test_model_viewport_that_already_is_in_local_view(self):
        self.setup_drawings(model_viewports=(1,))
        walls = {obj for obj, name in self.names.items() if name in ("Wall A", "Wall B")}
        tool.Blender.isolate_objects_in_viewport(tool.Blender.get_viewport_contexts()[1], walls)
        for name in "AC":
            self.activate(name)
            assert self.get_displayed() == [self.drawing(name), self.model(name)]

    def test_drawing_viewport_that_already_is_in_local_view(self):
        self.setup_drawings(model_viewports=(1,))
        viewport, model_viewport = tool.Blender.get_viewport_contexts()
        wall = next(obj for obj, name in self.names.items() if name == "Wall B")
        wall.select_set(True)
        tool.Blender.isolate_objects_in_viewport(viewport, {wall})
        region_3d = model_viewport["space_data"].region_3d
        position = (region_3d.view_location.copy(), region_3d.view_distance)
        self.activate("A")
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]
        assert (region_3d.view_location, region_3d.view_distance) == position

    def test_viewport_opened_later_displays_the_model(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        self.get_spaces()[2].region_3d.view_perspective = "PERSP"
        assert "Text A" in self.get_displayed()[2][1]
        self.activate("B")
        assert self.get_displayed() == [self.drawing("B"), self.model("B"), self.model("B")]

    def test_viewports_keep_shapes_of_objects(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        meshes = len(bpy.data.meshes)
        door_mesh_name = door.data.name
        assert len(door.data.vertices) == 8
        door.hide_set(False)

        self.activate("A")
        plan_door, model_door = self.get_displayed_doors()
        assert plan_door == door and len(plan_door.data.vertices) != 8
        assert model_door != door and len(model_door.data.vertices) == 8
        assert model_door.matrix_world == door.matrix_world and not tool.Ifc.get_entity(model_door)
        assert model_door.hide_render
        door.location.x += 1
        assert self.get_displayed_doors()[1].matrix_world == door.matrix_world

        # Shapes of the locked plan are kept too.
        self.activate("B", keep_viewport=True)
        self.add_section()
        self.activate("SECTION", keep_viewport=True)
        plan_door, section_door = self.get_displayed_doors()
        assert plan_door != door and len(plan_door.data.vertices) != 8
        assert section_door == door and len(section_door.data.vertices) == 8

        self.toggle_lock()
        bpy.ops.bim.activate_model()
        assert self.get_displayed_doors() == [door, door] and door.data.name == door_mesh_name
        assert not subject.get_document_props().viewport_copies
        assert not any(mesh.use_fake_user or not mesh.users for mesh in bpy.data.meshes)
        assert len(bpy.data.meshes) == meshes

    def test_copies_work_as_their_originals(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        door.color = (1, 0, 0, 1)
        door.display_type = "WIRE"
        self.activate("A")
        wall = next(obj for obj, name in self.names.items() if name == "Wall B")
        copy = self.get_displayed_doors()[1]
        assert copy != door and copy.color[:] == (1, 0, 0, 1) and copy.display_type == "WIRE"
        plan_vertices = len(door.data.vertices)
        # The original object is displayed in the viewport where it's selected, otherwise operators would ignore it.
        for viewport, vertices in enumerate((plan_vertices, 8)):
            for i in range(2):
                bpy.ops.object.select_all(action="DESELECT")
                for obj in (wall, self.get_displayed_doors()[1 - viewport if i else viewport]):
                    obj.select_set(True)
                    bpy.context.view_layer.objects.active = obj
                bpy.context.view_layer.update()
                assert set(bpy.context.selected_objects) == {wall, door} and not copy.select_get()
                assert bpy.context.view_layer.objects.active == door
            doors = self.get_displayed_doors()
            assert doors[1 - viewport] == door and doors[viewport] == copy
            assert [len(door.data.vertices) for door in doors] == [plan_vertices, 8]
            assert len(doors[viewport].data.vertices) == vertices
        assert [tool.Geometry.get_active_representation(door).ContextOfItems.ContextType, len(door.data.vertices)] == [
            "Plan",
            plan_vertices,
        ]
        door.color = (0, 1, 0, 1)
        for is_hidden in (True, False):
            door.hide_set(is_hidden)
            bpy.context.view_layer.update()
            assert copy.visible_get(viewport=self.get_spaces()[1]) != is_hidden
        assert copy.color[:] == (0, 1, 0, 1)
        # Both of them have the right shape again when the model is activated.
        bpy.ops.bim.activate_model()
        assert self.get_displayed_doors() == [door, door] and len(door.data.vertices) == 8

    def test_model_is_restored_after_drawings_without_some_of_its_objects(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        self.activate("C")
        bpy.ops.bim.activate_model()
        assert self.get_displayed_doors() == [door, door] and len(door.data.vertices) == 8

    def test_edited_and_deleted_objects_are_updated_in_the_model(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        assert len(self.get_displayed_doors()[1].data.vertices) == 8

        ifc_file = tool.Ifc.get()
        context = ifcopenshell.util.representation.get_context(ifc_file, "Model", "Body", "MODEL_VIEW")
        representation = ifcopenshell.api.geometry.add_door_representation(ifc_file, context=context)
        plan_representation = tool.Geometry.get_active_representation(door)
        tool.Model.replace_object_ifc_representation(context, door, representation)
        vertices = len(door.data.vertices)
        bonsai.core.geometry.switch_representation(
            tool.Ifc, tool.Geometry, obj=door, representation=plan_representation
        )
        plan_door, model_door = self.get_displayed_doors()
        assert plan_door == door and len(door.data.vertices) != vertices != 8
        assert model_door != door and len(model_door.data.vertices) == vertices
        assert all(mesh.users for mesh in bpy.data.meshes)

        bpy.data.objects.remove(door)
        bpy.context.view_layer.update()
        assert not model_door.matrix_world.to_scale().length

    def test_locked_drawing_displays_shapes_that_belong_there(self):
        self.setup_drawings()
        self.add_section()
        door = self.add_door()
        self.activate("A")
        plan = len(door.data.vertices)
        self.toggle_lock()

        def get_locked_shapes() -> dict[str, Union[int, None]]:
            return {name.split("/")[0]: v for name, v in self.get_displayed_shapes()[0].items() if "Door" in name}

        for activate in (lambda: self.activate("B"), bpy.ops.bim.activate_model, lambda: self.activate("SECTION")):
            activate()
            assert set(get_locked_shapes().values()) == {plan}
        self.get_spaces()[0].camera = tool.Ifc.get_object(self.drawings["SECTION"])
        self.activate("B")
        assert get_locked_shapes() == {"IfcDoor": 8}

    def test_locked_plan_after_editing_and_adding_objects(self):
        self.setup_drawings()
        self.add_section()
        door = self.add_door()
        self.activate("A")
        plan = len(door.data.vertices)
        self.activate("SECTION", keep_viewport=True)
        vertices = self.edit_door(door, width=1.5)
        plan_door, section_door = self.get_displayed_doors()
        assert section_door == door and len(plan_door.data.vertices) == plan != vertices
        assert plan_door.dimensions.x == pytest.approx(1.5)

        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = None
        bpy.context.scene.cursor.location = (3, 0, 0)
        bpy.ops.mesh.add_door()
        assert len(bpy.context.active_object.data.vertices) > plan
        self.activate("B", keep_viewport=True)
        doors = [v for name, v in self.get_displayed_shapes()[0].items() if "IfcDoor" in name]
        assert doors == [plan, plan]

    def test_plans_that_are_a_part_of_the_model(self):
        self.setup_drawings()
        self.add_section()
        ifc_file = tool.Ifc.get()
        body = ifcopenshell.util.representation.get_context(ifc_file, "Model", "Body", "MODEL_VIEW")
        context = ifcopenshell.api.context.add_context(
            ifc_file, "Model", "Body", "PLAN_VIEW", parent=body.ParentContext
        )
        door = self.add_door(context)
        self.activate("A")
        plan = len(door.data.vertices)
        self.activate("SECTION", keep_viewport=True)
        representation = tool.Geometry.get_active_representation(door)
        bonsai.core.geometry.switch_representation(tool.Ifc, tool.Geometry, obj=door, representation=representation)
        assert [len(obj.data.vertices) for obj in self.get_displayed_doors()] == [plan, 8] and plan != 8

    def test_models_without_subcontexts(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        body = tool.Geometry.get_active_representation(door)
        body.ContextOfItems = body.ContextOfItems.ParentContext
        self.activate("A")
        model_door = self.get_displayed_doors()[1]
        assert model_door != door and len(model_door.data.vertices) == 8
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[1]):
            bpy.ops.view3d.localview(frame_selected=False)
        self.redraw()
        assert len(self.get_displayed_doors()[1].data.vertices) == 8

    def test_copies_are_hidden_by_user(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        (copy,) = subject.get_viewport_copies()
        for obj, is_hidden in ((copy, True), (door, False), (door, True), (copy, False), (copy, True), (copy, False)):
            obj.hide_set(is_hidden)
            bpy.context.view_layer.update()
            assert door.hide_get() == copy.hide_get() == is_hidden

    def test_different_copies_of_an_element_are_hidden_together(self):
        self.setup_drawings(viewports=3, model_viewports=(0,))
        door = self.add_door()
        ifc_file = tool.Ifc.get()
        context = ifcopenshell.api.context.add_context(
            ifc_file,
            context_type="Model",
            context_identifier="Body",
            target_view="SECTION_VIEW",
            parent=ifcopenshell.util.representation.get_context(ifc_file, "Model"),
        )
        ifcopenshell.api.geometry.assign_representation(
            ifc_file,
            product=tool.Ifc.get_entity(door),
            representation=ifcopenshell.api.geometry.add_door_representation(ifc_file, context=context),
        )
        self.add_section()
        self.activate("A")
        self.toggle_lock(1)
        self.activate("SECTION")
        copies = subject.get_viewport_copies()
        assert len(copies) == 2 and set(copies.values()) == {door}
        for copy in copies:
            for is_hidden in (True, False):
                copy.hide_set(is_hidden)
                bpy.context.view_layer.update()
                assert [obj.hide_get() for obj in (door, *copies)] == [is_hidden] * 3

    def test_viewports_with_the_same_shapes_share_copies(self):
        self.setup_drawings(viewports=3, model_viewports=(0, 2))
        door = self.add_door()
        self.activate("A")
        (copy,) = subject.get_viewport_copies()
        assert self.get_displayed_doors() == [copy, door, copy]
        assert copy not in subject.get_drawing_objects(self.drawings["A"]) | subject.get_model_objects()
        assert copy.name not in subject.get_displayed_shapes(self.get_spaces()[0])

    def test_viewports_are_not_isolated_after_using_copies(self):
        self.setup_drawings()
        self.add_section()
        door = self.add_door()
        self.activate("A")
        self.toggle_lock()
        self.activate("SECTION")
        next(iter(subject.get_viewport_copies())).select_set(True)
        subject.sync_viewport_copies()
        assert self.get_displayed_doors()[0] == door
        self.toggle_lock()
        assert self.get_displayed_doors() == [door, door] and len(door.data.vertices) == 8
        assert not subject.get_document_props().viewports_isolated

    @pytest.mark.parametrize("is_locked", (True, False))
    def test_shapes_that_are_not_used_anymore_are_removed(self, is_locked: bool):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.add_door().data.use_fake_user = True
        self.activate("A")
        if is_locked:
            self.toggle_lock()
        meshes = []
        for _ in range(3):
            self.activate("B")
            self.activate("A")
            next(iter(subject.get_viewport_copies())).select_set(True)
            subject.sync_viewport_copies()
            bpy.ops.bim.activate_model()
            meshes.append(len(bpy.data.meshes))
        assert len(set(meshes)) == 1
        assert [mesh.name for mesh in bpy.data.meshes if mesh.use_fake_user]  # Only because user wants to keep it.

    def test_objects_that_are_deleted_by_activating_a_drawing(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        wall = next(obj for obj, name in self.names.items() if name == "Wall C")
        del self.names[wall]
        activate_drawing = subject.activate_drawing

        def activate_drawing_and_delete_wall(camera: bpy.types.Object) -> None:
            activate_drawing(camera)
            bpy.data.objects.remove(wall)

        monkeypatch.setattr(subject, "activate_drawing", activate_drawing_and_delete_wall)
        self.activate("A")
        camera, objs = self.model("A")
        assert self.get_displayed() == [self.drawing("A"), (camera, objs - {"Wall C"})]

    def test_representations_that_do_not_exist_anymore(self):
        self.setup_drawings()
        mesh = bpy.data.meshes.new("Mesh")
        for element_id in (0, self.drawings["A"].id(), 999999):  # Ids are reused by other elements.
            tool.Geometry.get_mesh_props(mesh).ifc_definition_id = element_id
            assert subject.get_data_context(mesh) is None

    def test_shapes_of_objects_that_were_replaced_are_not_restored(self):
        self.setup_drawings()
        wall = next(obj for obj, name in self.names.items() if name == "Wall A")
        data = wall.data
        curve = bpy.data.curves.new("Curve", "CURVE")
        tool.Geometry.get_mesh_props(curve).ifc_definition_id = self.drawings["A"].id()
        subject.restore_shapes({wall.name_full: curve})
        assert wall.data == data

    def test_elements_are_edited_after_their_copy_was_selected(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")

        def select_copy() -> None:
            (copy,) = subject.get_viewport_copies()
            copy.select_set(True)
            bpy.context.view_layer.update()

        select_copy()
        vertices = self.edit_door(door, width=2)
        plan_door, model_door = self.get_displayed_doors()
        assert model_door == door and len(model_door.data.vertices) == vertices
        x = [vertex.co.x for vertex in plan_door.data.vertices]
        assert max(x) - min(x) == pytest.approx(2)

        # Hidden viewports are updated when they are displayed again.
        self.toggle_maximized()
        select_copy()
        self.toggle_maximized()
        self.redraw()
        assert [len(door.data.vertices) for door in self.get_displayed_doors()] == [len(x), vertices]

    def test_elements_are_duplicated_and_deleted_in_different_viewports(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        plan_vertices = len(door.data.vertices)

        def get_doors(viewport: int) -> list[bpy.types.Object]:
            bpy.context.view_layer.update()
            space = self.get_spaces()[viewport]
            objs = [obj for obj in bpy.context.view_layer.objects if obj.visible_get(viewport=space)]
            return [obj for obj in objs if "IfcDoor" in obj.name and obj.matrix_world.to_scale().length]

        def run(viewport: int, operator: Callable[..., set[str]], **properties: Any) -> None:
            """Run the operator for all doors in the viewport."""
            bpy.ops.object.select_all(action="DESELECT")
            for obj in get_doors(viewport):
                obj.select_set(True)
            bpy.context.view_layer.update()
            with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[viewport]):
                operator(**properties)

        run(0, bpy.ops.bim.override_object_duplicate_move, is_interactive=False)
        self.activate("A")  # Until then new elements have the same shape in all viewports.
        doors = [[len(obj.data.vertices) for obj in get_doors(viewport)] for viewport in range(2)]
        assert doors == [[plan_vertices] * 2, [8] * 2]
        run(1, bpy.ops.bim.override_object_delete)
        assert not tool.Ifc.get().by_type("IfcDoor") and not get_doors(0) and not get_doors(1)

    def test_copies_that_are_excluded_from_the_view_layer(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        collection = subject.get_document_props().viewport_copies
        layer_collection = bpy.context.view_layer.layer_collection.children[collection.name]
        layer_collection.exclude = True
        door.hide_set(True)
        subject.sync_viewport_copies()
        door.hide_set(False)
        # The same for the original object.
        layer_collection.exclude = False
        door_layer_collection = tool.Blender.get_layer_collection(door.users_collection[0])
        door_layer_collection.exclude = True
        next(iter(subject.get_viewport_copies())).select_set(True)
        subject.sync_viewport_copies()
        door_layer_collection.exclude = False
        bpy.ops.bim.activate_model()
        assert self.get_displayed_doors() == [door, door]

    def test_copies_without_constraints_are_removed(self):
        self.setup_drawings(model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        self.get_displayed_doors()[1].constraints.clear()
        assert set(subject.get_viewport_copies().values()) == {None}
        subject.sync_viewport_copies()
        tool.Geometry.change_object_data(door, door.data.copy())
        bpy.ops.bim.activate_model()
        assert self.get_displayed_doors() == [door, door] and not subject.get_document_props().viewport_copies

    @pytest.mark.parametrize("has_objects", (True, False))
    def test_user_objects_in_the_collection_of_copies_are_kept(self, has_objects: bool):
        self.setup_drawings(model_viewports=(1,))
        self.add_door()
        self.activate("A")
        collection = subject.get_document_props().viewport_copies
        objs, child_collections = [], []
        if has_objects:
            objs = [bpy.data.objects.new("User", data) for data in (bpy.data.meshes.new("User"), None)]
            for obj in objs:
                collection.objects.link(obj)
        else:
            child_collections = [bpy.data.collections.new("User")]
            collection.children.link(child_collections[0])
        self.activate("B")
        self.activate("A")
        plan_door, model_door = self.get_displayed_doors()
        assert plan_door != model_door and len(model_door.data.vertices) == 8
        bpy.ops.bim.activate_model()
        assert collection.objects[:] == objs and collection.children[:] == child_collections
        assert all(obj.visible_get() for obj in objs)

    def test_viewports_follow_undo(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.run_and_push_undo(self.add_door)
        self.run_and_push_undo(lambda: self.activate("A"))
        displayed = self.get_displayed_shapes()
        assert displayed[1]["Copy of IfcDoor/Cube"] == 8 and "Copy of IfcDoor/Cube" not in displayed[0]
        self.run_and_push_undo(bpy.ops.bim.activate_model)
        displayed_model = self.get_displayed_shapes()
        assert displayed_model[0] == displayed_model[1] and displayed_model != displayed
        for step, shapes in (
            ("undo", displayed),
            ("undo", displayed_model),
            ("redo", displayed),
            ("redo", displayed_model),
        ):
            isolate_viewports = MagicMock(wraps=subject.isolate_viewports)
            with monkeypatch.context() as patch:
                patch.setattr(subject, "isolate_viewports", isolate_viewports)
                getattr(bpy.ops.ed, step)()
            # Undo already restores everything if viewports are not isolated from each other.
            assert isolate_viewports.called == (shapes == displayed)
            assert self.get_displayed_shapes() == shapes
            assert [bool(space.local_view) for space in self.get_spaces()] == [shapes == displayed] * 2

    def test_undo_while_some_viewports_did_not_exist_yet(self):
        self.setup_drawings(model_viewports=(1,))
        self.add_door()
        self.run_and_push_undo(lambda: self.activate("A"))
        displayed = self.get_displayed_shapes()
        self.run_and_push_undo(lambda: self.activate("B"))
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        self.get_spaces()[2].region_3d.view_perspective = "PERSP"
        self.redraw()
        bpy.ops.ed.undo()
        shapes = [Counter(shapes.values()) for shapes in self.get_displayed_shapes()]
        assert shapes == [Counter(shapes.values()) for shapes in (*displayed, displayed[1])]

    def test_undo_after_local_views_were_renumbered(self):
        self.setup_drawings(viewports=3, model_viewports=(0,))
        self.add_door()
        self.activate("A")
        displayed = [Counter(shapes.values()) for shapes in self.get_displayed_shapes()]
        self.toggle_maximized(2)
        bpy.ops.bim.activate_model()
        self.run_and_push_undo(lambda: self.activate("A"))
        self.toggle_maximized()
        self.run_and_push_undo(self.redraw)
        assert [Counter(shapes.values()) for shapes in self.get_displayed_shapes()] == displayed
        # The last viewport was the only one in local view, now other ones are there too.
        bpy.ops.ed.undo()
        assert [Counter(shapes.values()) for shapes in self.get_displayed_shapes()] == displayed

    def test_undo_after_local_view_of_the_model_was_renumbered(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        area = tool.Blender.get_viewport_contexts()[0]["area"]
        area.type = "CONSOLE"
        self.run_and_push_undo(lambda: self.activate("A"))
        area.type = "VIEW_3D"
        self.run_and_push_undo(self.redraw)
        displayed = [self.model("A"), self.model("A"), self.drawing("A")]
        assert self.get_displayed() == displayed
        # Local view that is used for the second viewport now belonged to the drawing.
        self.run_undo(bpy.ops.ed.undo)
        assert self.get_displayed() == displayed

    def test_undo_after_other_local_views_ended(self):
        self.setup_drawings(viewports=3, model_viewports=(1, 2))
        wall = next(obj for obj, name in self.names.items() if name == "Wall A")
        tool.Blender.isolate_objects_in_viewport(tool.Blender.get_viewport_contexts()[2], {wall})
        self.toggle_maximized()
        self.run_and_push_undo(lambda: self.activate("A"))
        self.toggle_maximized()
        self.run_and_push_undo(self.redraw)
        displayed = [self.drawing("A"), self.model("A"), self.model("A")]
        assert self.get_displayed() == displayed
        self.run_undo(bpy.ops.ed.undo)
        self.redraw()
        assert self.get_displayed() == displayed

    def test_undo_keeps_shapes_and_hidden_objects_of_locked_drawings(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.add_door()
        self.activate("A")
        self.activate("B", keep_viewport=True)
        self.run_and_push_undo(lambda: tool.Ifc.get_object(self.drawings["A"]).hide_set(False))
        for name in ("Wall A", "Wall B"):
            next(obj for obj, name_ in self.names.items() if name_ == name).hide_set(True)
        self.run_and_push_undo(lambda: None)
        displayed = self.get_displayed_shapes()
        self.run_and_push_undo(bpy.ops.bim.activate_model)
        bpy.ops.ed.undo()
        assert self.get_displayed_shapes() == displayed

    @pytest.mark.parametrize("view_perspective", ("CAMERA", "PERSP"))
    def test_undo_does_not_affect_locked_viewports(self, view_perspective: str):
        self.setup_drawings()
        self.run_and_push_undo(lambda: self.activate("A"))
        self.run_and_push_undo(lambda: self.activate("B"))
        self.run_and_push_undo(self.toggle_lock)
        self.get_spaces()[0].region_3d.view_perspective = view_perspective
        for step, name in (("undo", "B"), ("undo", "A"), ("redo", "B"), ("undo", "A")):
            self.run_undo(getattr(bpy.ops.ed, step))
            assert [objs for _, objs in self.get_displayed()] == [self.drawing("B")[1], self.drawing(name)[1]]

    def test_undo_does_not_affect_a_maximized_locked_viewport(self):
        self.setup_drawings(model_viewports=(1,))
        self.run_and_push_undo(lambda: self.activate("A"))
        self.run_and_push_undo(lambda: self.activate("B"))
        self.toggle_lock()
        self.toggle_maximized()
        self.run_undo(bpy.ops.ed.undo)
        assert self.get_displayed() == [self.drawing("B")]
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [self.drawing("B"), self.model("A")]

    def test_undo_while_a_viewport_only_keeps_its_camera(self):
        self.setup_drawings(viewports=3, model_viewports=(2,))
        self.activate("A")
        self.toggle_lock()
        self.run_and_push_undo(lambda: self.activate("B"))
        self.toggle_maximized(1)
        self.run_and_push_undo(lambda: self.activate("C", keep_viewport=True))
        for operator, name in ((bpy.ops.ed.undo, "B"), (bpy.ops.ed.redo, "C")):
            self.run_undo(operator)
            assert self.get_displayed() == [("Camera B", self.drawing(name)[1])]
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), ("Camera B", self.drawing("C")[1]), self.model("C")]

    def test_viewports_that_were_unlocked_before_undo(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("C")
        self.run_and_push_undo(lambda: self.activate("A", keep_viewport=True))
        assert self.get_displayed() == [self.drawing("C"), self.model("A"), self.drawing("A")]
        self.run_and_push_undo(self.toggle_lock)
        self.run_and_push_undo(lambda: self.activate("B"))
        for step, name in (("undo", "A"), ("undo", "A"), ("redo", "A"), ("redo", "B")):
            self.run_undo(getattr(bpy.ops.ed, step))
            # Undo doesn't lock the viewport again, so it displays the active drawing.
            assert self.get_displayed() == [self.drawing(name), self.model(name), self.drawing(name)]
        # The same if it's hidden at the moment.
        self.toggle_maximized(2)
        self.run_undo(bpy.ops.ed.undo)
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), self.model("A"), self.drawing("A")]

    def test_errors_do_not_affect_viewports(self, monkeypatch):
        self.setup_drawings(viewports=3, model_viewports=(0,))
        self.add_section()
        self.add_door()
        self.activate("A")
        self.activate("B", keep_viewport=True)
        displayed = self.get_displayed_shapes()

        def raise_error(*_):
            raise PermissionError

        with monkeypatch.context() as patch:
            patch.setattr(bonsai.bim.module.drawing.operator.CreateDrawing, "combine_svgs", raise_error)
            with pytest.raises(RuntimeError, match="PermissionError"):
                bpy.ops.bim.create_drawing()
        assert self.get_displayed_shapes() == displayed

        activate_drawing = subject.activate_drawing

        def fail_to_activate_drawing(camera: bpy.types.Object) -> None:
            activate_drawing(camera)  # It also fails by itself in edit mode after changing shapes.
            raise PermissionError

        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = next(obj for obj, name in self.names.items() if name == "Slab")
        bpy.ops.object.mode_set(mode="EDIT")
        monkeypatch.setattr(subject, "activate_drawing", fail_to_activate_drawing)
        meshes = len(bpy.data.meshes)
        for keep_viewport in (True, False):
            with pytest.raises(RuntimeError):
                self.activate("SECTION", keep_viewport)
            assert bpy.context.scene.camera == tool.Ifc.get_object(self.drawings["B"])
            assert self.get_displayed_shapes() == displayed and len(bpy.data.meshes) == meshes
            assert self.get_locks() == [False, True, False]
            assert self.get_perspectives() == ["PERSP", "CAMERA", "CAMERA"]

    def test_cameras_are_still_kept_after_errors(self, monkeypatch):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.toggle_maximized(1)
        self.activate("A", keep_viewport=True)
        self.toggle_maximized()
        displayed = [self.drawing("A"), ("Camera B", self.drawing("A")[1])]
        assert self.get_displayed() == displayed
        with monkeypatch.context() as patch:
            patch.setattr(subject, "activate_drawing", MagicMock(side_effect=PermissionError))
            with pytest.raises(RuntimeError, match="PermissionError"):
                self.activate("C")
        self.redraw()
        assert self.get_displayed() == displayed

    def test_viewports_leave_the_camera_again_after_errors(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        monkeypatch.setattr(subject, "activate_drawing", MagicMock(side_effect=PermissionError))
        with pytest.raises(RuntimeError, match="PermissionError"):
            self.activate("B")
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]
        assert self.get_perspectives() == ["CAMERA", "PERSP"]

    def test_errors_while_all_viewports_display_the_same(self, monkeypatch):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        activate_drawing = subject.activate_drawing

        def fail_to_activate_drawing(camera: bpy.types.Object) -> None:
            activate_drawing(camera)
            self.add_cube("IfcWall", size=1, location=(0, 0, 0))  # Annotations may be loaded too.
            raise PermissionError

        monkeypatch.setattr(subject, "activate_drawing", fail_to_activate_drawing)
        with pytest.raises(RuntimeError, match="PermissionError") as error:
            self.activate("B")
        assert "TypeError" not in str(error.value)
        self.assert_only_drawing_is_visible("A")

    def test_hidden_viewports_are_updated_when_they_are_displayed_again(self):
        self.setup_drawings(model_viewports=(1,))
        self.add_section()
        self.names[tool.Ifc.get_object(self.drawings["SECTION"])] = "Camera SECTION"
        door = self.add_door()

        def activate_model() -> None:
            with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
                bpy.ops.bim.activate_model()

        self.activate("A")
        self.toggle_maximized()
        self.activate("B")
        self.redraw()
        assert self.get_displayed() == [self.drawing("B")]
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [self.drawing("B"), self.model("B")]
        assert self.get_displayed_shapes()[1]["Copy of IfcDoor/Cube"] == 8

        # The model displays the original object again, because it has the same shape in the section.
        self.toggle_maximized()
        self.activate("SECTION")
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed_doors() == [door, door] and len(door.data.vertices) == 8

        # New annotations are not a part of the model.
        self.toggle_maximized()
        text = bonsai.core.drawing.add_annotation(
            tool.Ifc,
            tool.Collector,
            tool.Drawing,
            drawing=self.drawings["SECTION"],
            object_type="TEXT",
            relating_type=None,
        )
        self.toggle_maximized()
        self.redraw()
        assert [text.visible_get(viewport=space) for space in self.get_spaces()] == [True, False]

        # The only open viewport always displays objects of the active drawing.
        self.toggle_maximized()
        self.activate("B", keep_viewport=True)
        assert self.get_displayed() == [("Camera SECTION", self.drawing("B")[1])]
        activate_model()
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [("Camera SECTION", self.model("B")[1]), self.model("B")]
        assert not any(space.local_view for space in self.get_spaces())

    def test_model_next_to_a_maximized_viewport(self):
        self.setup_drawings(model_viewports=(1,))
        self.toggle_maximized()
        self.activate("A")
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]

    def test_locked_viewports_that_are_hidden_before_anything_is_isolated(self):
        self.setup_drawings(viewports=3, model_viewports=(0, 1))
        self.activate("C")
        bpy.ops.bim.activate_model()
        self.toggle_lock()
        for name in "AB":
            self.toggle_maximized(2)
            assert len(self.get_spaces()) == 1
            self.activate(name)
            assert self.get_displayed() == [self.drawing(name)]
            self.toggle_maximized()
            self.redraw()
            displayed = [objs for _, objs in self.get_displayed()]
            assert displayed == [self.model(name)[1], self.model(name)[1], self.drawing(name)[1]]

    def test_locked_viewport_that_left_its_camera_while_it_is_hidden(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.get_spaces()[0].region_3d.view_perspective = "PERSP"
        self.toggle_maximized(1)
        self.activate("B")
        self.toggle_maximized()
        self.redraw()
        assert [objs for _, objs in self.get_displayed()] == [self.drawing("A")[1], self.drawing("B")[1]]

    def test_own_local_view_next_to_isolated_viewports_that_are_hidden(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_maximized()
        bpy.ops.bim.activate_model()
        viewport = tool.Blender.get_viewport_contexts()[0]
        tool.Blender.isolate_objects_in_viewport(viewport, set())
        subject.leave_isolated_viewports()
        assert viewport["space_data"].local_view

    def test_hidden_viewports_stay_outdated_until_they_are_updated(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.toggle_maximized()
        self.activate("B")
        self.toggle_maximized()
        subject.outdate_hidden_viewports()
        assert [subject.is_viewport_outdated(space) for space in self.get_spaces()] == [False, True]
        # Nothing is updated while something is activated or without a viewport.
        with bpy.context.temp_override(area=None):
            subject.check_drawn_viewport()
        self.redraw()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        viewport, other_viewport = tool.Blender.get_viewport_contexts()
        with subject.keep_viewports([other_viewport["space_data"]]), bpy.context.temp_override(**viewport):
            assert subject.should_update_viewport(viewport["space_data"])
            subject.check_drawn_viewport()
        assert not bpy.app.timers.is_registered(subject.sync_drawn_viewports)

    def test_locked_viewports_of_other_workspaces(self):
        self.setup_drawings()
        self.activate("A")
        areas = [area for screen in bpy.data.screens if screen != bpy.context.screen for area in screen.areas]
        space = next(area.spaces.active for area in areas if area.type == "VIEW_3D")
        assert not subject.get_hidden_viewports()
        space.use_local_camera = True
        space.camera = tool.Ifc.get_object(self.drawings["A"])
        assert subject.get_hidden_viewports() == [space]
        self.activate("B")
        assert self.get_displayed() == [self.drawing("B")] * 2
        assert subject.get_viewport_state(space) == [None, self.drawings["A"].id(), False]

    def test_the_last_viewport_is_updated_after_closing_other_ones(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        viewport, model_viewport = tool.Blender.get_viewport_contexts()
        model_viewport["area"].type = "CONSOLE"
        monkeypatch.setattr(subject, "get_hidden_viewports", lambda: [])
        with bpy.context.temp_override(**viewport):
            bpy.ops.view3d.localview(frame_selected=False)
        assert self.get_displayed() != [self.drawing("A")]
        self.redraw()
        self.assert_only_drawing_is_visible("A")

    def test_hidden_viewports_follow_the_model(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        door = self.add_door()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.toggle_maximized(2)
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.bim.activate_model()
        for name in ("B", "C"):
            self.toggle_maximized()
            self.redraw()
            assert self.get_displayed()[1:] == [
                self.model(name),
                self.model("B") if name == "B" else self.drawing(name),
            ]
            assert self.get_displayed_shapes()[1][door.name] == 8
            self.toggle_maximized(2)
            with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
                self.activate("C")

    def test_locked_viewport_is_maximized(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        for active_drawing in ("B", None):
            if not active_drawing:
                bpy.ops.bim.activate_model()
            displayed = self.get_displayed()
            self.toggle_maximized()
            self.redraw()
            assert self.get_displayed() == [self.drawing("A")]
            self.toggle_maximized()
            self.redraw()
            assert self.get_displayed() == displayed

    def test_new_viewports_with_pointers_of_closed_ones(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        space, model_space = self.get_spaces()
        pointer = model_space.as_pointer()
        subject.isolated_viewports[1234] = subject.isolated_viewports.pop(pointer)
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            subject.check_drawn_viewport()
        assert set(subject.isolated_viewports) == {space.as_pointer()}
        # It has a state, but that's about the closed viewport.
        model_space.region_3d.view_perspective = "CAMERA"
        assert subject.get_displayed_drawing_id(model_space) == self.drawings["A"].id()
        assert subject.is_viewport_outdated(model_space)

    def test_previous_camera_is_kept_in_a_maximized_viewport(self):
        self.setup_drawings(viewports=3, model_viewports=(2,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.toggle_maximized(1)
        self.activate("A", keep_viewport=True)
        displayed = ("Camera B", self.drawing("A")[1])
        assert self.get_displayed() == [displayed]
        # It isn't locked, unlike the first one.
        self.toggle_maximized()
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), displayed, self.model("A")]
        self.activate("C")
        assert self.get_displayed() == [self.drawing("A"), self.drawing("C"), self.model("C")]
        assert self.get_locks() == [True, False, False]

    def test_model_locked_without_a_camera_is_replaced_in_a_maximized_viewport(self):
        self.setup_drawings(model_viewports=(0, 1))
        assert not bpy.context.scene.camera
        self.toggle_lock()
        self.toggle_maximized()
        self.activate("A", keep_viewport=True)
        self.toggle_maximized()
        self.redraw()
        displayed = [subject.get_displayed_drawing_id(space) for space in self.get_spaces()]
        assert displayed == [self.drawings["A"].id(), 0]
        assert not subject.is_viewport_locked(self.get_spaces()[0])

    @pytest.mark.parametrize("model_viewport", (0, 1))
    def test_new_viewports_display_the_same_as_the_ones_they_were_split_from(self, monkeypatch, model_viewport: int):
        self.setup_drawings(model_viewports=(model_viewport,))
        self.add_door()
        self.activate("A")
        self.toggle_lock(1 - model_viewport)
        displayed = [Counter(shapes.values()) for shapes in self.get_displayed_shapes()]
        assert displayed[0] != displayed[1]
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        assert [bool(space.local_view) for space in self.get_spaces()] == [True, True, False]
        sync_viewports = MagicMock(wraps=subject.sync_viewports)
        monkeypatch.setattr(subject, "sync_viewports", sync_viewports)
        for _ in range(3):
            self.redraw()
        sync_viewports.assert_called_once()
        assert [Counter(shapes.values()) for shapes in self.get_displayed_shapes()] == [*displayed, displayed[0]]

    def test_viewports_that_left_local_view_are_isolated_again(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        next(obj for obj, name in self.names.items() if name == "Wall A").hide_set(True)
        displayed = [(camera, objs - {"Wall A"}) for camera, objs in (self.drawing("A"), self.model("A"))]
        for viewport in tool.Blender.get_viewport_contexts():
            with bpy.context.temp_override(**viewport):
                bpy.ops.view3d.localview(frame_selected=False)
            assert self.get_displayed() != displayed
            self.redraw()
            assert self.get_displayed() == displayed

    def test_camera_is_kept_after_leaving_local_view(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.activate("C", keep_viewport=True)
        assert self.get_displayed() == [self.drawing("A"), ("Camera B", self.drawing("C")[1])]
        self.toggle_lock(1)
        assert self.get_displayed() == [self.drawing("A"), self.drawing("C")]
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[1]):
            bpy.ops.view3d.localview(frame_selected=False)
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), self.drawing("C")]

    def test_isolated_viewports_are_saved_in_files(self):
        self.setup_drawings(model_viewports=(1,))
        subject.load_isolated_viewports()
        assert not subject.isolated_viewports
        self.activate("A")
        space, model_space = (space.as_pointer() for space in self.get_spaces())
        for is_maximized in (False, True):
            if is_maximized:
                self.toggle_maximized()
            subject.isolated_viewports = {}
            subject.load_isolated_viewports()
            assert set(subject.isolated_viewports) == {space, model_space}
            assert json.loads(subject.get_document_props().isolated_viewports) == {
                str(space): [subject.isolated_viewports[space], self.drawings["A"].id(), True],
                str(model_space): [subject.isolated_viewports[model_space], 0, not is_maximized],
            }
        # Viewports of other workspaces.
        self.toggle_maximized()
        tool.Blender.get_viewport_contexts()[1]["area"].type = "CONSOLE"
        subject.isolated_viewports = {}
        subject.load_isolated_viewports()
        assert [hidden_space.as_pointer() for hidden_space in subject.get_hidden_viewports()] == [model_space]
        # Viewports of the previous file are not isolated in a new one.
        subject.get_document_props().isolated_viewports = ""
        subject.load_isolated_viewports()
        assert not subject.isolated_viewports

    @pytest.mark.parametrize("load_ui", (True, False))
    def test_opened_files_display_the_same(self, tmp_path: Path, load_ui: bool):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        self.get_spaces()[0].region_3d.view_perspective = "PERSP"
        drawing_ids = {name: drawing.id() for name, drawing in self.drawings.items()}
        bpy.ops.bim.save_project(filepath=tool.Ifc.get_path())
        path = str(tmp_path / "test.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path)
        self.run_undo(lambda: bpy.ops.wm.open_mainfile(filepath=path, load_ui=load_ui))
        self.drawings = {name: tool.Ifc.get().by_id(drawing_id) for name, drawing_id in drawing_ids.items()}
        states = subject.get_document_props().isolated_viewports
        self.redraw()
        assert subject.get_document_props().isolated_viewports == states
        for name in ("B", "C"):
            if name != "B":
                self.activate(name)
            self.redraw()
            assert self.get_displayed() == [self.drawing("A"), self.model(name), self.drawing(name)]
            displayed_ids = [subject.get_displayed_drawing_id(space) for space in self.get_spaces()]
            assert displayed_ids == [drawing_ids["A"], 0, drawing_ids[name]]
            assert [subject.is_viewport_locked(space) for space in self.get_spaces()] == [True, False, False]

    def test_viewports_are_updated_after_leaving_local_view_ends(self, monkeypatch):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        register_timer = MagicMock()
        monkeypatch.setattr(bpy.app.timers, "register", register_timer)
        viewport = tool.Blender.get_viewport_contexts()[1]
        with bpy.context.temp_override(**viewport):
            bpy.ops.view3d.localview(frame_selected=False)
            subject.check_drawn_viewport()
        animation = bpy.context.preferences.view.smooth_view / 1000
        assert animation and register_timer.call_args.kwargs["first_interval"] > animation
        # There's no animation in other cases.
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        subject.outdate_hidden_viewports()
        self.get_spaces()[0].use_local_camera = False
        for viewport in (tool.Blender.get_viewport_contexts()[i] for i in (0, 2)):
            register_timer.reset_mock()
            with bpy.context.temp_override(**viewport):
                subject.check_drawn_viewport()
            assert register_timer.call_args.kwargs["first_interval"] == 0

    def test_files_opened_without_their_viewports(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        subject.leave_local_views()  # Viewports of the previous file are kept if "Load UI" is disabled.
        subject.load_isolated_viewports()
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]

    def test_files_opened_without_their_project(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.add_door()
        self.activate("A")
        monkeypatch.setattr(tool.Ifc, "get", lambda: None)
        self.redraw()
        assert not any(space.local_view for space in self.get_spaces())
        assert not subject.get_document_props().viewport_copies

    @pytest.mark.parametrize("is_model_active", (False, True))
    def test_project_loaded_into_the_same_session(self, is_model_active: bool):
        self.setup_drawings(model_viewports=(1,))
        self.add_door()
        self.activate("A")
        if is_model_active:
            bpy.ops.bim.activate_model()
        path = tool.Ifc.get_path()
        bpy.ops.bim.save_project(filepath=path)
        bpy.ops.bim.load_project(filepath=path, should_start_fresh_session=False)
        assert not any(space.local_view for space in self.get_spaces())
        assert not subject.get_document_props().viewport_copies
        drawing_ids = {name: drawing.id() for name, drawing in self.drawings.items()}
        for name in "AB":
            bpy.ops.bim.activate_drawing(drawing=drawing_ids[name])
            drawings = [subject.get_displayed_drawing_id(space) for space in self.get_spaces()]
            assert drawings == [drawing_ids[name], 0]
        bpy.ops.bim.activate_model()
        assert not subject.get_document_props().viewports_isolated

    def get_created_drawing_walls(self, name: str) -> set[str]:
        subject.get_camera_props(bpy.context.scene.camera).cut_mode = "BISECT"
        bpy.ops.bim.create_drawing()
        svg = Path(subject.get_document_uri(subject.get_drawing_document(self.drawings[name]))).read_text()
        walls = {name: tool.Ifc.get_entity(obj).GlobalId for obj, name in self.names.items() if "Wall" in name}
        return {name for name, guid in walls.items() if guid in svg}

    def get_created_drawing_cuts(self, name: str) -> int:
        """Get a number of objects that are cut in the created drawing."""
        self.get_created_drawing_walls(name)
        svg = ET.parse(subject.get_document_uri(subject.get_drawing_document(self.drawings[name])))
        return len([element for element in svg.iter() if "cut" in element.get("class", "").split()])

    def test_objects_of_other_viewports_are_not_in_the_created_drawing(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.activate("B", keep_viewport=True)
        assert self.get_created_drawing_walls("B") == {"Wall B"}
        assert self.get_displayed() == [self.drawing("A"), self.model("B"), self.drawing("B")]

    @pytest.mark.parametrize("viewports", (1, 3))
    def test_creating_all_drawings_does_not_change_viewports(self, monkeypatch, viewports: int):
        self.setup_drawings(viewports=viewports, model_viewports=(1,))
        self.activate("A")
        if viewports > 1:
            self.toggle_lock()
            self.activate("B")
        displayed, locks, perspectives = self.get_displayed(), self.get_locks(), self.get_perspectives()
        overlays = [space.overlay for space in self.get_spaces()]
        for overlay in overlays:
            overlay.show_relationship_lines = False

        def create_drawings(*_) -> set[str]:
            """The operator also redraws windows, which is not possible in background mode."""
            for name in ("A", "B", "C", self.names[bpy.context.scene.camera][-1]):
                self.activate(name, keep_viewport=True)
                assert self.get_locks() == locks
                assert {name for obj, name in self.names.items() if obj.visible_get()} == self.drawing(name)[1]
            return {"FINISHED"}

        monkeypatch.setattr(bonsai.bim.module.drawing.operator.CreateDrawing, "create_drawings", create_drawings)
        bpy.ops.bim.create_drawing(print_all=True)
        assert self.get_displayed() == displayed
        assert self.get_locks() == locks and self.get_perspectives() == perspectives
        # Styles of the created drawings affect only the viewport where they were activated.
        assert [overlay.show_relationship_lines for overlay in overlays] == [False] * (viewports - 1) + [True]

    def test_creating_all_drawings_displays_new_references(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        self.add_section()

        def create_drawings(*_) -> set[str]:
            for name in ("SECTION", "A", "A"):
                self.activate(name, keep_viewport=True)
            return {"FINISHED"}

        annotations = set(tool.Ifc.get().by_type("IfcAnnotation"))
        monkeypatch.setattr(bonsai.bim.module.drawing.operator.CreateDrawing, "create_drawings", create_drawings)
        bpy.ops.bim.create_drawing(print_all=True)
        new_annotations = set(tool.Ifc.get().by_type("IfcAnnotation")) - annotations
        (reference,) = [annotation for annotation in new_annotations if annotation.ObjectType == "SECTION"]
        obj = tool.Ifc.get_object(reference)
        assert [obj.visible_get(viewport=space) for space in self.get_spaces()] == [True, False]

    def test_no_drawings_are_selected_to_be_created(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        bpy.ops.bim.create_drawing(print_all=True)
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]

    def test_locked_drawing_is_created_while_the_model_is_active(self):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        bpy.ops.bim.activate_model()
        assert self.get_created_drawing_cuts("A") == 1
        wall = next(obj for obj, name in self.names.items() if name == "Wall A")
        wall.local_view_set(self.get_spaces()[0], False)
        displayed = self.get_displayed()
        assert self.get_created_drawing_cuts("A") == 0 and self.get_displayed() == displayed

    def test_locked_drawing_with_other_shapes_is_created(self, monkeypatch):
        self.setup_drawings()
        door = self.add_door()
        self.activate("A")
        self.toggle_lock()
        plan_vertices = len(door.data.vertices)
        bpy.ops.bim.activate_model()
        assert len(door.data.vertices) == 8
        created_shapes = []

        def create_drawings(*_) -> set[str]:
            created_shapes.append(len(door.data.vertices))
            assert {name for obj, name in self.names.items() if obj.visible_get()} == self.drawing("A")[1]
            assert door.visible_get()  # Copies aren't rendered.
            return {"FINISHED"}

        monkeypatch.setattr(bonsai.bim.module.drawing.operator.CreateDrawing, "create_drawings", create_drawings)
        bpy.ops.bim.create_drawing()
        assert created_shapes == [plan_vertices] and len(door.data.vertices) == 8

    def test_creating_an_underlay_does_not_change_viewports(self, monkeypatch):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        pset = tool.Pset.get_element_pset(self.drawings["B"], "EPset_Drawing")
        ifcopenshell.api.pset.edit_pset(tool.Ifc.get(), pset=pset, properties={"HasUnderlay": True})
        displayed = self.get_displayed_shapes()

        def generate_underlay(*_) -> None:
            assert self.get_displayed() == [self.drawing("B")] * 3
            assert self.get_locks() == [False] * 3 and self.get_perspectives() == ["CAMERA"] * 3

        create_drawing = bonsai.bim.module.drawing.operator.CreateDrawing
        generate_underlay = MagicMock(side_effect=generate_underlay)
        monkeypatch.setattr(create_drawing, "generate_underlay", generate_underlay)
        bpy.ops.bim.create_drawing()
        generate_underlay.assert_called_once()
        assert self.get_displayed_shapes() == displayed
        assert self.get_locks() == [True, False, False]
        assert self.get_perspectives() == ["CAMERA", "PERSP", "CAMERA"]

    def test_viewports_locked_to_a_removed_drawing_follow_other_ones(self):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        self.activate("A")
        self.toggle_lock()
        self.activate("B")

        def remove(name: str) -> None:
            for obj in [obj for obj, name_ in self.names.items() if name_ in (f"Camera {name}", f"Text {name}")]:
                del self.names[obj]
            self.load_drawings()
            bpy.ops.bim.remove_drawing(drawing=self.drawings.pop(name).id())

        remove("A")
        assert self.get_displayed() == [self.drawing("B"), self.model("B"), self.drawing("B")]
        assert self.get_locks() == [False] * 3
        self.toggle_lock()
        self.activate("C")
        remove("C")  # The model is displayed instead of the active drawing.
        displayed = [
            {name for obj, name in self.names.items() if obj.visible_get(viewport=s)} for s in self.get_spaces()
        ]
        assert displayed == [self.drawing("B")[1], self.model("B")[1], self.model("B")[1]]

    def test_objects_of_a_closed_viewport_are_not_in_the_created_drawing(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        tool.Blender.get_viewport_contexts()[1]["area"].type = "CONSOLE"
        assert self.get_created_drawing_walls("A") == {"Wall A"}
        assert self.get_displayed() == [self.drawing("A")]
        # The viewport still exists if its area was only switched to another editor.
        monkeypatch.setattr(subject, "get_hidden_viewports", lambda: [])
        assert self.get_created_drawing_walls("A") == {"Wall A"}
        self.assert_only_drawing_is_visible("A")

    def test_the_last_open_viewport_is_not_isolated(self, monkeypatch):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        tool.Blender.get_viewport_contexts()[1]["area"].type = "CONSOLE"
        monkeypatch.setattr(subject, "get_hidden_viewports", lambda: [])
        self.activate("B")
        self.assert_only_drawing_is_visible("B")
        assert not subject.get_document_props().viewports_isolated

    def test_drawings_are_created_without_open_viewports(self):
        self.setup_drawings(model_viewports=(1,))
        self.activate("A")
        areas = [viewport["area"] for viewport in tool.Blender.get_viewport_contexts()]
        for area in areas:
            area.type = "CONSOLE"
        assert self.get_created_drawing_walls("A") == {"Wall A"}
        for area in areas:
            area.type = "VIEW_3D"
        self.redraw()
        assert self.get_displayed() == [self.drawing("A"), self.model("A")]

    def decorate_viewports(self, monkeypatch, decorator: BaseDecorator) -> DecorationsHandler:
        """Decorate texts in all viewports without using GPU, twice since viewports are constantly redrawn."""
        handler = object.__new__(DecorationsHandler)
        handler.decorators = {"TEXT": decorator}
        monkeypatch.setattr(DecorationsHandler, "installed", True)
        for name, value in (("data", {}), ("data_by_viewport", {}), ("is_loaded", False)):
            monkeypatch.setattr(DecoratorData, name, value)
        for viewport in tool.Blender.get_viewport_contexts() * 2:
            with bpy.context.temp_override(**viewport):
                handler(bpy.context)
        return handler

    def test_viewports_are_decorated_with_their_own_drawings(self, monkeypatch):
        class Decorator(BaseDecorator):
            def __init__(self):
                super().__init__()
                self.decorated = []

            def decorate(self, context, obj):
                direction = [round(i) for i in self.get_annotation_direction(context, obj)]
                values = (self.get_camera_width_mm(), direction, self.format_value(context, 1.2345))
                self.decorated.append((context.space_data, obj, *values))

        self.setup_drawings(viewports=4, model_viewports=(1,))
        cameras = {name: tool.Ifc.get_object(drawing) for name, drawing in self.drawings.items()}
        for name, width, rotation, decimal_places in (("A", 10, 0, 0), ("B", 20, np.pi / 2, 1), ("C", 40, np.pi, 3)):
            props = subject.get_camera_props(cameras[name])
            props.width = props.height = width
            props.update_camera_resolution()
            cameras[name].rotation_euler.z = rotation
            pset = tool.Pset.get_element_pset(self.drawings[name], "EPset_Drawing")
            ifcopenshell.api.pset.edit_pset(tool.Ifc.get(), pset=pset, properties={"DecimalPlaces": decimal_places})
        spaces = self.get_spaces()
        self.activate("A")
        self.activate("B")
        spaces[2].use_local_camera = True
        spaces[2].camera = cameras["B"]
        self.activate("A")
        self.activate("C", keep_viewport=True)
        assert [subject.get_viewport_drawing(space) for space in spaces] == [
            self.drawings["A"],
            None,
            self.drawings["B"],
            self.drawings["C"],
        ]

        monkeypatch.setattr(bonsai.bim.module.drawing.decoration, "gpu", MagicMock())
        decorator = Decorator()
        self.decorate_viewports(monkeypatch, decorator)
        scale = subject.get_scale_ratio(subject.get_diagram_scale(cameras["A"])["Scale"])
        expected = [
            (spaces[0], "Text A", scale * 10, [1, 0], "1"),
            (spaces[2], "Text B", scale * 20, [0, -1], "1.2"),
            (spaces[3], "Text C", scale * 40, [-1, 0], "1.234"),
        ]
        assert [(space, self.names[obj], *values) for space, obj, *values in decorator.decorated] == expected * 2

    def test_viewports_that_display_the_same_are_decorated(self, monkeypatch):
        self.setup_drawings()
        self.activate("A")
        decorator = MagicMock()

        def get_decorated() -> list[str]:
            decorator.reset_mock()
            self.decorate_viewports(monkeypatch, decorator)
            return [self.names[call.args[1]] for call in decorator.decorate.call_args_list]

        assert get_decorated() == ["Text A"] * 4
        cuts = self.get_displayed_cuts(monkeypatch)
        assert cuts[0] and cuts[0] == cuts[1]
        camera = bpy.context.scene.camera
        bpy.context.scene.camera = None
        assert get_decorated() == []
        bpy.context.scene.camera = camera
        bpy.ops.bim.activate_model()
        assert self.get_perspectives() == ["CAMERA"] * 2 and get_decorated() == []

    def test_viewports_are_decorated_after_undo(self, monkeypatch):
        self.setup_drawings()
        self.activate("A")
        self.toggle_lock()
        self.run_and_push_undo(lambda: self.activate("B"))
        self.run_and_push_undo(bpy.ops.bim.activate_model)
        decorator = MagicMock()
        handler = self.decorate_viewports(monkeypatch, decorator)
        self.run_undo(bpy.ops.ed.undo)
        decorator.reset_mock()
        for viewport in tool.Blender.get_viewport_contexts():
            with bpy.context.temp_override(**viewport):
                handler(bpy.context)
        assert [self.names[call.args[1]] for call in decorator.decorate.call_args_list] == ["Text A", "Text B"]

    def test_annotations_removed_from_local_view_are_not_decorated(self, monkeypatch):
        self.setup_drawings(viewports=3)
        self.activate("A")
        for viewport in range(2):
            self.toggle_lock(viewport)
        self.activate("B")
        text = next(obj for obj, name in self.names.items() if name == "Text A")
        spaces = self.get_spaces()
        text.local_view_set(spaces[1], False)
        bpy.context.view_layer.update()
        decorated = []
        decorator = MagicMock(decorate=lambda context, obj: decorated.append((context.space_data, self.names[obj])))
        handler = self.decorate_viewports(monkeypatch, decorator)
        assert decorated == [(spaces[0], "Text A"), (spaces[2], "Text B")] * 2
        # Decorations are updated only after UI data was refreshed, e.g. by some operator.
        text.local_view_set(spaces[0], False)
        decorated.clear()
        for is_loaded in (True, False):
            DecoratorData.is_loaded = is_loaded
            with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
                handler(bpy.context)
        assert decorated == [(spaces[0], "Text A")]
        text.local_view_set(spaces[0], True)
        # Each locked viewport keeps its own objects.
        self.activate("C")
        assert [text.visible_get(viewport=space) for space in self.get_spaces()] == [True, False, False]

    def test_model_viewed_through_the_camera_is_not_decorated(self, monkeypatch):
        self.setup_drawings(model_viewports=(0,))
        bpy.context.scene.camera = tool.Ifc.get_object(self.drawings["A"])
        self.activate("A")
        self.get_spaces()[0].region_3d.view_perspective = "CAMERA"
        decorator = MagicMock()
        self.decorate_viewports(monkeypatch, decorator)
        assert [self.names[call.args[1]] for call in decorator.decorate.call_args_list] == ["Text A"] * 2

    def get_displayed_cuts(self, monkeypatch, only_selected: bool = False) -> list[list[tuple[float, float, float]]]:
        """Get vertices of the cut lines displayed in each viewport, without using GPU."""
        cuts = []
        selected_color = tool.Blender.get_addon_preferences().decorator_color_selected[:]

        def draw_batch(_, shader_type, vertices, color, *args):
            if shader_type == "LINES" and (not only_selected or color[:] == selected_color):
                cuts[-1].extend(vertices)

        monkeypatch.setattr(bonsai.bim.module.drawing.decoration, "gpu", MagicMock())
        monkeypatch.setattr(CutDecorator, "draw_batch", draw_batch)
        decorator = CutDecorator()
        for viewport in tool.Blender.get_viewport_contexts():
            cuts.append([])
            with bpy.context.temp_override(**viewport):
                decorator(bpy.context)
        return cuts

    def test_viewports_display_cuts_of_their_own_drawings(self, monkeypatch):
        self.setup_drawings(viewports=3, model_viewports=(1,))
        walls = {name[-1]: obj for obj, name in self.names.items() if "Wall" in name}
        cameras = {name: tool.Ifc.get_object(drawing) for name, drawing in self.drawings.items()}
        cameras["B"].location.z -= 1
        bpy.ops.mesh.primitive_cube_add()  # Objects without IFC data are not cut.
        self.activate("A")
        self.activate("B", keep_viewport=True)
        cuts = [subject.bisect_mesh(walls[name], cameras[name])[0] for name in "AB"]
        assert cuts[0] and cuts[1]
        expected = [cuts[0], [], cuts[1]]
        assert self.get_displayed_cuts(monkeypatch) == expected
        assert set(DecoratorData.locked_cuts) == {self.drawings["A"].id()}
        # Nothing has changed, so there's no need to calculate it again.
        monkeypatch.setattr(subject, "bisect_mesh", MagicMock(side_effect=AssertionError))
        assert self.get_displayed_cuts(monkeypatch) == expected
        DecoratorData.slice_cache[0] = ([], [])
        self.activate("C")
        caches = (
            DecoratorData.cut_cache,
            DecoratorData.slice_cache,
            DecoratorData.fill_cache,
            DecoratorData.locked_cuts,
        )
        assert not any(caches)

    def test_cuts_of_locked_drawings_are_kept_when_the_model_is_activated(self, monkeypatch):
        self.setup_drawings()
        tool.Model.get_model_props().show_cut_decorator = True
        uninstall = MagicMock()
        monkeypatch.setattr(CutDecorator, "uninstall", uninstall)
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        cuts = self.get_displayed_cuts(monkeypatch)
        assert all(cuts)
        uninstall.reset_mock()
        self.toggle_lock()
        uninstall.assert_not_called()
        self.activate("A")
        self.toggle_lock()
        self.activate("B")
        uninstall.reset_mock()
        bpy.ops.bim.activate_model()
        subject.sync_viewports()
        uninstall.assert_not_called()
        assert self.get_displayed_cuts(monkeypatch) == [cuts[0], []]
        # The active drawing may not have a camera anymore.
        camera = bpy.context.scene.camera
        bpy.context.scene.camera = None
        assert self.get_displayed_cuts(monkeypatch) == [cuts[0], []]
        bpy.context.scene.camera = camera
        uninstall.assert_not_called()
        self.toggle_lock()
        uninstall.assert_called_once()
        # User may enable it again in the model.
        subject.sync_viewports()
        uninstall.assert_called_once()
        self.activate("A")
        uninstall.reset_mock()
        bpy.ops.bim.activate_model()
        uninstall.assert_called_once()

    def test_cut_of_objects_that_are_displayed_by_copies(self, monkeypatch):
        self.setup_drawings()
        door = self.add_door()
        plan_camera = tool.Ifc.get_object(self.drawings["A"])
        plan_camera.location.z = 0.6  # Low enough to cut the door.
        self.add_section()
        self.activate("SECTION")
        self.activate("A", keep_viewport=True)
        section_door, plan_door = self.get_displayed_doors()
        assert section_door != door and plan_door == door
        section_cut, plan_cut = self.get_displayed_cuts(monkeypatch)
        section_camera = tool.Ifc.get_object(self.drawings["SECTION"])
        door_cut = subject.bisect_mesh(section_door, section_camera)[0]
        assert door_cut and set(door_cut) <= set(section_cut) and not set(door_cut) & set(plan_cut)

        # Selected objects may be moved at any time.
        door.select_set(True)
        door.location.x += 0.1
        bpy.context.view_layer.update()
        moved_door_cut = subject.bisect_mesh(section_door, section_camera)[0]
        section_cut = self.get_displayed_cuts(monkeypatch)[0]
        assert moved_door_cut and set(moved_door_cut) <= set(section_cut) and not set(door_cut) & set(section_cut)
        assert self.get_displayed_cuts(monkeypatch, only_selected=True)[0] == moved_door_cut
        slices = DecoratorData.locked_cuts[self.drawings["SECTION"].id()]["slice_cache"]
        slices[tool.Ifc.get_entity(door).id()] = ([(1, 2, 3)], [])
        assert self.get_displayed_cuts(monkeypatch, only_selected=True)[0] == [*moved_door_cut, (1, 2, 3)]
        slices.clear()

        # Viewports that were opened later display both the door and its copy.
        door_cut = subject.bisect_mesh(section_door, plan_camera)[0]
        with bpy.context.temp_override(**tool.Blender.get_viewport_contexts()[0]):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.5)
        new_space = self.get_spaces()[2]
        new_space.use_local_camera = False
        assert door_cut and section_door.visible_get(viewport=new_space)
        monkeypatch.setattr(CutDecorator, "is_camera_moved", lambda _: True)  # Recalculate everything.
        new_cut = self.get_displayed_cuts(monkeypatch)[2]
        assert new_cut and not set(door_cut) & set(new_cut)
        bpy.data.objects.remove(door)
        assert self.get_displayed_cuts(monkeypatch)[0]

    def test_cuts_are_calculated_again_after_recalculating_a_fill(self, monkeypatch):
        self.setup_drawings()
        self.activate("A")
        self.activate("B", keep_viewport=True)
        cuts = self.get_displayed_cuts(monkeypatch)
        next(obj for obj, name in self.names.items() if name == "Slab").select_set(True)
        bpy.ops.bim.recalculate_fill()
        assert not DecoratorData.cut_cache and not DecoratorData.locked_cuts
        assert self.get_displayed_cuts(monkeypatch) == cuts

    def test_model_is_not_decorated(self):
        self.setup_drawings(viewports=3, model_viewports=(1, 2))
        camera_a, camera_b = (tool.Ifc.get_object(self.drawings[name]) for name in "AB")
        bpy.context.scene.camera = camera_b
        assert [subject.get_displayed_camera(space) for space in self.get_spaces()] == [camera_b] * 3
        self.activate("A")
        assert [subject.get_displayed_camera(space) for space in self.get_spaces()] == [camera_a, None, None]
        self.activate("B", keep_viewport=True)
        assert [subject.get_displayed_camera(space) for space in self.get_spaces()] == [camera_a, camera_b, None]
