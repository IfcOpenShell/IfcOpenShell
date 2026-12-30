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

import numpy as np

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.root
import ifcopenshell.util.representation as subject
import test.bootstrap


class TestRepresentation(test.bootstrap.IFC4):
    def test_contexts_representations_and_guess_type(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Rep Test"
        )
        model_ctx = ifcopenshell.api.context.add_context(ifc_file, context_type="Model")
        body_sub = ifcopenshell.api.context.add_context(
            ifc_file,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=model_ctx,
        )
        plan_ctx = ifcopenshell.api.context.add_context(ifc_file, context_type="Plan")

        assert subject.get_context(ifc_file, "Model") == model_ctx
        assert subject.get_context(ifc_file, "Model", "Body", "MODEL_VIEW") == body_sub

        prioritised = subject.get_prioritised_contexts(ifc_file)
        assert prioritised[0] == body_sub
        assert model_ctx in prioritised
        assert plan_ctx in prioritised

        pt = ifc_file.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        assert subject.guess_type([pt]) == "Point"

        bbox = ifc_file.create_entity(
            "IfcBoundingBox",
            Corner=pt,
            XDim=1.0,
            YDim=2.0,
            ZDim=3.0,
        )
        assert subject.guess_type([bbox]) == "BoundingBox"

        rep_body = ifc_file.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=body_sub,
            RepresentationIdentifier="Body",
            RepresentationType="BoundingBox",
            Items=[bbox],
        )
        assert subject.is_representation_of_context(rep_body, body_sub) is True
        assert (
            subject.is_representation_of_context(
                rep_body, "Model", "Body", "MODEL_VIEW"
            )
            is True
        )
        assert subject.is_representation_of_context(rep_body, "Plan") is False

        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall")
        pds = ifc_file.create_entity(
            "IfcProductDefinitionShape", Representations=[rep_body]
        )
        wall.Representation = pds

        assert list(subject.get_representations_iter(wall)) == [rep_body]
        assert (
            subject.get_representation(wall, "Model", "Body", "MODEL_VIEW") == rep_body
        )
        assert subject.get_part_of_product(wall, body_sub) == pds

        resolved_items = subject.resolve_items(rep_body)
        assert len(resolved_items) == 1
        assert resolved_items[0]["item"] == bbox
        assert np.allclose(resolved_items[0]["matrix"], np.eye(4))
        assert list(subject.resolve_base_items(rep_body)) == [bbox]
        assert subject.resolve_representation(rep_body) == rep_body

        ref_line = subject.get_reference_line(wall, fallback_length=4.5)
        assert np.allclose(ref_line[0], np.array([0.0, 0.0]))
        assert np.allclose(ref_line[1], np.array([4.5, 0.0]))

    def test_mapped_representation_shape_aspect_and_material_style(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Mapped Test"
        )
        model_ctx = ifcopenshell.api.context.add_context(ifc_file, context_type="Model")
        body_sub = ifcopenshell.api.context.add_context(
            ifc_file,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=model_ctx,
        )

        pt = ifc_file.create_entity("IfcCartesianPoint", Coordinates=(1.0, 2.0, 0.0))
        base_rep = ifc_file.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=body_sub,
            RepresentationIdentifier="Body",
            RepresentationType="Point",
            Items=[pt],
        )

        origin = ifc_file.create_entity("IfcAxis2Placement3D", Location=pt)
        rep_map = ifc_file.create_entity(
            "IfcRepresentationMap",
            MappingOrigin=origin,
            MappedRepresentation=base_rep,
        )
        mapped_item = ifc_file.create_entity(
            "IfcMappedItem",
            MappingSource=rep_map,
            MappingTarget=ifc_file.create_entity(
                "IfcCartesianTransformationOperator3D"
            ),
        )
        mapped_rep = ifc_file.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=body_sub,
            RepresentationIdentifier="Body",
            RepresentationType="MappedRepresentation",
            Items=[mapped_item],
        )

        assert subject.guess_type([mapped_item]) == "MappedRepresentation"
        assert subject.resolve_representation(mapped_rep) == base_rep
        assert list(subject.resolve_base_items(mapped_rep)) == [pt]

        wall_type = ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcWallType", name="WT1"
        )
        wall_type.RepresentationMaps = [rep_map]
        assert list(subject.get_representations_iter(wall_type)) == [base_rep]
        assert subject.get_representation(wall_type, body_sub) == base_rep

        aspect = ifc_file.create_entity(
            "IfcShapeAspect",
            Name="AspectA",
            ShapeRepresentations=[base_rep],
        )
        assert subject.get_item_shape_aspect(base_rep, pt) == aspect

        style = ifc_file.create_entity("IfcSurfaceStyle", Name="StyleA", Side="BOTH")
        styled_item = ifc_file.create_entity("IfcStyledItem", Item=pt, Styles=[style])
        mat_rep = ifc_file.create_entity(
            "IfcRepresentation",
            ContextOfItems=body_sub,
            RepresentationIdentifier="Style",
            Items=[styled_item],
        )
        material = ifc_file.create_entity("IfcMaterial", Name="Concrete")
        ifc_file.create_entity(
            "IfcMaterialDefinitionRepresentation",
            Representations=[mat_rep],
            RepresentedMaterial=material,
        )
        assert subject.get_material_style(material, body_sub) == style
