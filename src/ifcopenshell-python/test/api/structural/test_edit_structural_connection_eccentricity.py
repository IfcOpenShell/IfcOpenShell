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


def _make_curve_member(file, start=(0.0, 0.0, 0.0), end=(4.0, 0.0, 0.0), axis=(0.0, 0.0, 1.0)):
    member = ifcopenshell.api.root.create_entity(file, ifc_class="IfcStructuralCurveMember")
    if hasattr(member, "Axis"):
        member.Axis = file.createIfcDirection(axis)
    v0 = file.createIfcVertexPoint(file.createIfcCartesianPoint(start))
    v1 = file.createIfcVertexPoint(file.createIfcCartesianPoint(end))
    edge = file.createIfcEdge(v0, v1)
    rep = file.createIfcTopologyRepresentation(None, "Reference", "Edge", [edge])
    member.Representation = file.createIfcProductDefinitionShape(None, None, [rep])
    return member


def _make_point_connection(file, coords=(0.0, 0.0, 0.0)):
    connection = ifcopenshell.api.root.create_entity(file, ifc_class="IfcStructuralPointConnection")
    v = file.createIfcVertexPoint(file.createIfcCartesianPoint(coords))
    rep = file.createIfcTopologyRepresentation(None, "Reference", "Vertex", [v])
    connection.Representation = file.createIfcProductDefinitionShape(None, None, [rep])
    return connection


class TestEditStructuralConnectionEccentricity(test.bootstrap.IFC4):
    def test_derives_start_end_point_and_eccentricity_from_geometry(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(5.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.0, 0.2, -0.3))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
        )
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(self.file, name="Pin")
        rel.AppliedCondition = condition
        rel.Name = "StartConn"
        original_gid = rel.GlobalId

        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

        assert updated.is_a("IfcRelConnectsWithEccentricity")
        assert updated.GlobalId == original_gid
        assert updated.Name == "StartConn"
        assert updated.AppliedCondition == condition
        assert updated.RelatingStructuralMember == member
        assert updated.RelatedStructuralConnection == connection
        assert len(self.file.by_type("IfcRelConnectsStructuralMember")) == 1

        constraint = updated.ConnectionConstraint
        assert constraint.is_a("IfcConnectionPointEccentricity")
        assert constraint.PointOnRelatingElement.is_a("IfcVertexPoint")
        assert constraint.PointOnRelatedElement.is_a("IfcVertexPoint")
        assert constraint.PointOnRelatingElement.VertexGeometry.Coordinates == pytest.approx((0.0, 0.0, 0.0))
        assert constraint.PointOnRelatedElement.VertexGeometry.Coordinates == pytest.approx((0.0, 0.2, -0.3))
        assert constraint.EccentricityInX == pytest.approx(0.0)
        assert constraint.EccentricityInY == pytest.approx(-0.2)
        assert constraint.EccentricityInZ == pytest.approx(0.3)

    def test_derives_far_end_point_as_L_zero_zero(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(6.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(6.25, 0.0, -0.5))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
        )

        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

        constraint = updated.ConnectionConstraint
        assert constraint.PointOnRelatingElement.VertexGeometry.Coordinates == pytest.approx((6.0, 0.0, 0.0))
        assert constraint.PointOnRelatedElement.VertexGeometry.Coordinates == pytest.approx((6.25, 0.0, -0.5))
        assert constraint.EccentricityInX == pytest.approx(-0.25)
        assert constraint.EccentricityInY == pytest.approx(0.0)
        assert constraint.EccentricityInZ == pytest.approx(0.5)

    def test_vertical_column_end_in_member_local_axes(self):
        # Vertical column from z=0 to z=3 with Axis=(1, 0, 0): local X=(0,0,1), local Z=(1,0,0), local Y=(0,1,0)
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(0.0, 0.0, 3.0), axis=(1.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.4, 0.0, 3.5))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file,
            relating_structural_member=member,
            related_structural_connection=connection,
        )

        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

        constraint = updated.ConnectionConstraint
        assert constraint.PointOnRelatingElement.VertexGeometry.Coordinates == pytest.approx((3.0, 0.0, 0.0))
        assert constraint.PointOnRelatedElement.VertexGeometry.Coordinates == pytest.approx((0.4, 0.0, 3.5))
        assert constraint.EccentricityInX == pytest.approx(-0.5)
        assert constraint.EccentricityInY == pytest.approx(0.0)
        assert constraint.EccentricityInZ == pytest.approx(-0.4)

    def test_updating_existing_eccentricity_syncs_in_place(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(4.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.0, 0.0, -0.2))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        ecc_rel = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        original_id = ecc_rel.id()

        # Move connection vertex to the far end
        v = connection.Representation.Representations[0].Items[0]
        v.VertexGeometry.Coordinates = (4.0, 0.1, -0.5)

        same_rel = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=ecc_rel)
        assert same_rel.id() == original_id
        c = same_rel.ConnectionConstraint
        assert c.PointOnRelatingElement.VertexGeometry.Coordinates == pytest.approx((4.0, 0.0, 0.0))
        assert c.PointOnRelatedElement.VertexGeometry.Coordinates == pytest.approx((4.0, 0.1, -0.5))
        assert (c.EccentricityInX, c.EccentricityInY, c.EccentricityInZ) == pytest.approx((0.0, -0.1, 0.5))
        assert len(self.file.by_type("IfcConnectionPointEccentricity")) == 1

    def test_removing_eccentricity_downgrades_and_cleans_constraint(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(4.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.0, 0.0, -0.3))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(self.file, name="Fixed")
        rel.AppliedCondition = condition
        ecc_rel = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        gid = ecc_rel.GlobalId

        downgraded = ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=ecc_rel, remove=True
        )
        assert downgraded.is_a() == "IfcRelConnectsStructuralMember"
        assert downgraded.GlobalId == gid
        assert downgraded.AppliedCondition == condition
        assert not self.file.by_type("IfcRelConnectsWithEccentricity")
        assert not self.file.by_type("IfcConnectionPointEccentricity")

    def test_removing_eccentricity_on_plain_relation_is_noop(self):
        member = _make_curve_member(self.file)
        connection = _make_point_connection(self.file)
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        result = ifcopenshell.api.structural.edit_structural_connection_eccentricity(
            self.file, relation=rel, remove=True
        )
        assert result == rel

    def test_remove_connection_condition_cleans_up_eccentricity_constraint(self):
        member = _make_curve_member(self.file)
        connection = _make_point_connection(self.file, coords=(0.0, 0.0, -0.2))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        ecc_rel = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        assert len(self.file.by_type("IfcConnectionPointEccentricity")) == 1
        ifcopenshell.api.structural.remove_structural_connection_condition(self.file, relation=ecc_rel)
        assert not self.file.by_type("IfcRelConnectsWithEccentricity")
        assert not self.file.by_type("IfcConnectionPointEccentricity")

    def test_rejects_non_point_connection(self):
        member = _make_curve_member(self.file)
        curve_conn = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveConnection")
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=curve_conn
        )
        with pytest.raises(ValueError, match="IfcStructuralPointConnection"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

    def test_rejects_non_connection_relation(self):
        member = _make_curve_member(self.file)
        with pytest.raises(ValueError, match="IfcRelConnectsStructuralMember"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=member)

    def test_rejects_surface_member(self):
        surface = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralSurfaceMember")
        connection = _make_point_connection(self.file, coords=(0.0, 0.0, -0.2))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=surface, related_structural_connection=connection
        )
        with pytest.raises(ValueError, match="IfcStructuralCurveMember"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

    def test_rejects_member_without_edge_topology(self):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveMember")
        connection = _make_point_connection(self.file, coords=(0.0, 0.0, -0.2))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        with pytest.raises(ValueError, match="IfcEdge"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

    def test_rejects_connection_without_vertex_topology(self):
        member = _make_curve_member(self.file)
        connection = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralPointConnection")
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        with pytest.raises(ValueError, match="IfcVertexPoint"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

    def test_rejects_zero_eccentricity_coincident_connection(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(4.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(4.0, 0.0, 0.0))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        with pytest.raises(ValueError, match="coincides"):
            ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)

    def test_rotated_member_placement_eccentricity_in_local_axes(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(4.0, 0.0, 0.0))
        member.ObjectPlacement = self.file.createIfcLocalPlacement(
            None,
            self.file.createIfcAxis2Placement3D(
                self.file.createIfcCartesianPoint((0.0, 0.0, 0.0)),
                self.file.createIfcDirection((0.0, 0.0, 1.0)),
                self.file.createIfcDirection((0.0, 1.0, 0.0)),
            ),
        )
        connection = _make_point_connection(self.file, coords=(0.0, 4.5, 0.0))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        c = updated.ConnectionConstraint
        assert (c.EccentricityInX, c.EccentricityInY, c.EccentricityInZ) == pytest.approx((-0.5, 0.0, 0.0))


class TestEditStructuralConnectionEccentricityIFC2X3(test.bootstrap.IFC2X3, TestEditStructuralConnectionEccentricity):
    def test_derives_start_end_point_and_eccentricity_from_geometry(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(5.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.0, 0.2, -0.3))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        constraint = updated.ConnectionConstraint
        assert constraint.PointOnRelatingElement.is_a("IfcCartesianPoint")
        assert constraint.PointOnRelatedElement.is_a("IfcCartesianPoint")
        assert constraint.PointOnRelatingElement.Coordinates == pytest.approx((0.0, 0.0, 0.0))
        assert constraint.PointOnRelatedElement.Coordinates == pytest.approx((0.0, 0.2, -0.3))
        assert (constraint.EccentricityInX, constraint.EccentricityInY, constraint.EccentricityInZ) == pytest.approx(
            (0.0, -0.2, 0.3)
        )

    def test_derives_far_end_point_as_L_zero_zero(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(6.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(6.25, 0.0, -0.5))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        constraint = updated.ConnectionConstraint
        assert constraint.PointOnRelatingElement.Coordinates == pytest.approx((6.0, 0.0, 0.0))
        assert constraint.PointOnRelatedElement.Coordinates == pytest.approx((6.25, 0.0, -0.5))
        assert (constraint.EccentricityInX, constraint.EccentricityInY, constraint.EccentricityInZ) == pytest.approx(
            (-0.25, 0.0, 0.5)
        )

    def test_vertical_column_end_in_member_local_axes(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(0.0, 0.0, 3.0), axis=(1.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.4, 0.0, 3.5))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        updated = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        constraint = updated.ConnectionConstraint
        assert constraint.PointOnRelatingElement.Coordinates == pytest.approx((3.0, 0.0, 0.0))
        assert constraint.PointOnRelatedElement.Coordinates == pytest.approx((0.4, 0.0, 3.5))

    def test_updating_existing_eccentricity_syncs_in_place(self):
        member = _make_curve_member(self.file, start=(0.0, 0.0, 0.0), end=(4.0, 0.0, 0.0))
        connection = _make_point_connection(self.file, coords=(0.0, 0.0, -0.2))
        rel = ifcopenshell.api.structural.add_structural_member_connection(
            self.file, relating_structural_member=member, related_structural_connection=connection
        )
        ecc_rel = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=rel)
        v = connection.Representation.Representations[0].Items[0]
        v.VertexGeometry.Coordinates = (4.0, 0.1, -0.5)
        same_rel = ifcopenshell.api.structural.edit_structural_connection_eccentricity(self.file, relation=ecc_rel)
        c = same_rel.ConnectionConstraint
        assert c.PointOnRelatingElement.Coordinates == pytest.approx((4.0, 0.0, 0.0))
        assert c.PointOnRelatedElement.Coordinates == pytest.approx((4.0, 0.1, -0.5))
        assert (c.EccentricityInX, c.EccentricityInY, c.EccentricityInZ) == pytest.approx((0.0, -0.1, 0.5))
