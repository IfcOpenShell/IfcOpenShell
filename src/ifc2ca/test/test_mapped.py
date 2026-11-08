# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import Ifc2CAError


def _map_beam(project, generator, axis1=None):
    """Replace the beam's edge by a mapped item: the edge along X at ground level, lifted to its height by
    the mapping and, with axis1, turned so that X maps onto axis1."""
    f = project.file
    beam = next(m for m in f.by_type("IfcStructuralCurveMember") if m.Name == "B1")
    (representation,) = beam.Representation.Representations

    def vertex(xyz):
        return f.create_entity("IfcVertexPoint", VertexGeometry=f.create_entity("IfcCartesianPoint", Coordinates=xyz))

    source = f.create_entity(
        "IfcTopologyRepresentation",
        ContextOfItems=representation.ContextOfItems,
        RepresentationIdentifier="Reference",
        RepresentationType="Edge",
        Items=[
            f.create_entity("IfcEdge", EdgeStart=vertex((0.0, 0.0, 0.0)), EdgeEnd=vertex((generator.SPAN, 0.0, 0.0)))
        ],
    )
    origin = f.create_entity(
        "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    )
    target = f.create_entity(
        "IfcCartesianTransformationOperator3D",
        LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, generator.HEIGHT)),
        Scale=1.0,
        Axis1=f.create_entity("IfcDirection", DirectionRatios=axis1) if axis1 else None,
        Axis3=f.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)) if axis1 else None,
    )
    item = f.create_entity(
        "IfcMappedItem",
        MappingSource=f.create_entity("IfcRepresentationMap", MappingOrigin=origin, MappedRepresentation=source),
        MappingTarget=target,
    )
    beam.Representation.Representations = [
        f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=representation.ContextOfItems,
            RepresentationIdentifier="Reference",
            RepresentationType="MappedRepresentation",
            Items=[item],
        )
    ]
    return source


def _beam(data):
    return next(m for m in data["members"] if m["Name"] == "B1")


def test_a_mapped_edge_is_read_where_the_mapping_places_it(generator, portal_frame_path):
    reference = Ifc2CA(portal_frame_path)
    expected = _beam(reference.parse_model(reference.get_models()[0]))
    project = Ifc2CA(portal_frame_path)
    _map_beam(project, generator)
    beam = _beam(project.parse_model(project.get_models()[0]))
    assert beam["geometry_type"] == "Edge"
    assert np.allclose(beam["geometry"], expected["geometry"])
    assert np.allclose(beam["orientation"], expected["orientation"])
    assert beam["loads"] == expected["loads"]


def test_a_rotated_mapping_turns_the_edge(generator, portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    _map_beam(project, generator, axis1=(0.0, 1.0, 0.0))
    beam = _beam(project.parse_model(project.get_models()[0]))
    assert np.allclose(beam["geometry"], [(0.0, 0.0, generator.HEIGHT), (0.0, generator.SPAN, generator.HEIGHT)])


def test_a_mapped_face_is_refused(generator, portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    source = _map_beam(project, generator)
    source.RepresentationType = "Face"
    with pytest.raises(Ifc2CAError, match="mapped representation"):
        project.parse_model(project.get_models()[0])
