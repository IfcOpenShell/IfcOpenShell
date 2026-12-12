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
#
# This file was generated with the assistance of an AI coding tool.

import pytest

import ifcopenshell.api.root
import ifcopenshell.api.structural
import test.bootstrap


class TestEditStructuralConnectionEccentricity(test.bootstrap.IFC4):
    def _create_member_and_point_connection(self):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveMember")
        connection = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralPointConnection")
        return member, connection

    def test_adding_eccentricity_upgrades_relation_and_preserves_attributes(self):
        member, connection = self._create_member_and_point_connection()
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(
            self.file, name="Release", connection=rel
        )
        rel.Name = "ColumnTop"
        rel.Description = "Rigid offset"
        rel.SupportedLength = 0.6
        original_guid = rel.GlobalId

        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=rel, eccentricity=(0.0, 0.0, -0.6)
        )

        assert updated.is_a("IfcRelConnectsWithEccentricity")
        assert updated.GlobalId == original_guid
        assert updated.Name == "ColumnTop"
        assert updated.Description == "Rigid offset"
        assert updated.SupportedLength == 0.6
        assert updated.RelatingStructuralMember == member
        assert updated.RelatedStructuralConnection == connection
        assert updated.AppliedCondition == condition
        assert len(self.file.by_type("IfcRelConnectsStructuralMember")) == 1

        constraint = updated.ConnectionConstraint
        assert constraint.is_a("IfcConnectionPointEccentricity")
        if self.file.schema != "IFC2X3":
            assert constraint.PointOnRelatingElement.is_a("IfcVertexPoint")
            assert constraint.PointOnRelatedElement.is_a("IfcVertexPoint")
            assert constraint.PointOnRelatingElement.VertexGeometry.Coordinates == (0.0, 0.0, 0.0)
            assert constraint.PointOnRelatedElement.VertexGeometry.Coordinates == (0.0, 0.0, 0.0)
        else:
            assert constraint.PointOnRelatingElement.Coordinates == (0.0, 0.0, 0.0)
        assert (constraint.EccentricityInX, constraint.EccentricityInY, constraint.EccentricityInZ) == (0.0, 0.0, -0.6)

    def test_inferred_and_explicit_point_on_relating_element(self):
        member, connection = self._create_member_and_point_connection()
        # Give the member a 2-vertex edge from (0, 0, 0) to (4, 0, 0) and place the connection at (4, 0, -0.5).
        v0 = self.file.create_entity("IfcVertexPoint", VertexGeometry=self.file.createIfcCartesianPoint((0.0, 0.0, 0.0)))
        v1 = self.file.create_entity("IfcVertexPoint", VertexGeometry=self.file.createIfcCartesianPoint((4.0, 0.0, 0.0)))
        edge = self.file.create_entity("IfcEdge", EdgeStart=v0, EdgeEnd=v1)
        rep_m = self.file.create_entity("IfcTopologyRepresentation", Items=[edge])
        member.Representation = self.file.create_entity("IfcProductDefinitionShape", Representations=[rep_m])
        vc = self.file.create_entity("IfcVertexPoint", VertexGeometry=self.file.createIfcCartesianPoint((4.0, 0.0, -0.5)))
        rep_c = self.file.create_entity("IfcTopologyRepresentation", Items=[vc])
        connection.Representation = self.file.create_entity("IfcProductDefinitionShape", Representations=[rep_c])

        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
            eccentricity=(0.0, 0.0, 0.5),
        )
        pt = rel.ConnectionConstraint.PointOnRelatingElement
        coords = pt.VertexGeometry.Coordinates if pt.is_a("IfcVertexPoint") else pt.Coordinates
        assert coords == (4.0, 0.0, 0.0)

        # Explicit override updates PointOnRelatingElement in-place
        ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=rel, eccentricity=(0.0, 0.0, 0.6), point_on_relating_element=(3.8, 0.0, 0.0)
        )
        pt2 = rel.ConnectionConstraint.PointOnRelatingElement
        coords2 = pt2.VertexGeometry.Coordinates if pt2.is_a("IfcVertexPoint") else pt2.Coordinates
        assert coords2 == (3.8, 0.0, 0.0)

    def test_updating_existing_eccentricity_in_place(self):
        member, connection = self._create_member_and_point_connection()
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
            eccentricity=(0.15, 0.0, 0.0),
        )
        custom_point = self.file.createIfcCartesianPoint((1.0, 2.0, 3.0))
        rel.ConnectionConstraint.PointOnRelatingElement = custom_point
        original_id = rel.id()
        original_guid = rel.GlobalId

        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=rel, eccentricity=(0.4, -0.1, 0.0)
        )

        assert updated.id() == original_id
        assert updated.GlobalId == original_guid
        assert updated.ConnectionConstraint.PointOnRelatingElement == custom_point
        assert (
            updated.ConnectionConstraint.EccentricityInX,
            updated.ConnectionConstraint.EccentricityInY,
            updated.ConnectionConstraint.EccentricityInZ,
        ) == (0.4, -0.1, 0.0)

    def test_removing_eccentricity_downgrades_relation_and_cleans_constraint(self):
        member, connection = self._create_member_and_point_connection()
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
            eccentricity=(0.2, 0.0, -0.3),
        )
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(
            self.file, name="Hinge", connection=rel
        )
        original_guid = rel.GlobalId

        downgraded = ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=rel, eccentricity=None
        )

        assert downgraded.is_a() == "IfcRelConnectsStructuralMember"
        assert downgraded.GlobalId == original_guid
        assert downgraded.AppliedCondition == condition
        assert downgraded.RelatingStructuralMember == member
        assert downgraded.RelatedStructuralConnection == connection
        assert not self.file.by_type("IfcRelConnectsWithEccentricity")
        assert not self.file.by_type("IfcConnectionPointEccentricity")
        assert not self.file.by_type("IfcCartesianPoint")

    def test_removing_eccentricity_from_plain_relation_is_noop(self):
        member, connection = self._create_member_and_point_connection()
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        result = ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=rel, eccentricity=None
        )
        assert result == rel

    def test_non_point_connection_is_rejected(self):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralSurfaceMember")
        curve_conn = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveConnection")

        with pytest.raises(ValueError, match="IfcStructuralPointConnection"):
            ifcopenshell.api.structural.add_structural_member_connection(
                self.file,
                relating_structural_member=member,
                related_structural_connection=curve_conn,
                eccentricity=(0.1, 0.0, 0.0),
            )
        assert not self.file.by_type("IfcRelConnectsStructuralMember")

        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=curve_conn
        )
        with pytest.raises(ValueError, match="IfcStructuralPointConnection"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(
                self.file, relation=rel, eccentricity=(0.1, 0.0, 0.0)
            )
        assert rel.is_a() == "IfcRelConnectsStructuralMember"

    def test_boundary_condition_edits_preserve_eccentricity(self):
        member, connection = self._create_member_and_point_connection()
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
            eccentricity=(0.0, 0.0, -0.5),
        )
        ifcopenshell.api.structural.add_structural_boundary_condition(self.file, name="Release", connection=rel)
        assert rel.is_a("IfcRelConnectsWithEccentricity")
        assert rel.ConnectionConstraint.EccentricityInZ == -0.5

        ifcopenshell.api.structural.remove_structural_boundary_condition(self.file, connection=rel)
        assert rel.is_a("IfcRelConnectsWithEccentricity")
        assert rel.AppliedCondition is None
        assert rel.ConnectionConstraint.EccentricityInZ == -0.5

    def test_removing_connection_condition_cleans_up_eccentricity_constraint(self):
        member, connection = self._create_member_and_point_connection()
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
            eccentricity=(0.25, 0.0, 0.0),
        )
        ifcopenshell.api.structural.remove_structural_connection_condition(self.file, relation=rel)
        assert not self.file.by_type("IfcRelConnectsStructuralMember")
        assert not self.file.by_type("IfcConnectionPointEccentricity")
        assert not self.file.by_type("IfcCartesianPoint")


class TestEditStructuralConnectionEccentricityIFC2X3(test.bootstrap.IFC2X3, TestEditStructuralConnectionEccentricity):
    pass
