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
# This file was generated with the assistance of an AI coding tool.

import ifcopenshell.api.root
import ifcopenshell.api.structural
import test.bootstrap


class TestUnassignProduct(test.bootstrap.IFC4):
    def test_removing_the_only_link(self):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralSurfaceMember")
        wall = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
        ifcopenshell.api.structural.assign_product(self.file, relating_product=member, related_object=wall)
        ifcopenshell.api.structural.unassign_product(self.file, relating_product=member, related_object=wall)
        assert not self.file.by_type("IfcRelAssignsToProduct")

    def test_keeping_the_other_objects_assigned(self):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralSurfaceMember")
        wall1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
        wall2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
        ifcopenshell.api.structural.assign_product(self.file, relating_product=member, related_object=wall1)
        rel = ifcopenshell.api.structural.assign_product(self.file, relating_product=member, related_object=wall2)
        ifcopenshell.api.structural.unassign_product(self.file, relating_product=member, related_object=wall1)
        assert rel.RelatedObjects == (wall2,)

    def test_leaving_a_link_to_another_product(self):
        member1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveMember")
        member2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveMember")
        beam = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBeam")
        ifcopenshell.api.structural.assign_product(self.file, relating_product=member1, related_object=beam)
        rel = ifcopenshell.api.structural.assign_product(self.file, relating_product=member2, related_object=beam)
        ifcopenshell.api.structural.unassign_product(self.file, relating_product=member1, related_object=beam)
        assert list(self.file.by_type("IfcRelAssignsToProduct")) == [rel]
        assert rel.RelatedObjects == (beam,)

    def test_doing_nothing_when_not_linked(self):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralSurfaceMember")
        wall = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
        rel = ifcopenshell.api.structural.assign_product(self.file, relating_product=member, related_object=wall)
        # The other way round is a different relationship.
        ifcopenshell.api.structural.unassign_product(self.file, relating_product=wall, related_object=member)
        assert rel.RelatedObjects == (wall,)


class TestUnassignProductIFC2X3(test.bootstrap.IFC2X3, TestUnassignProduct):
    pass
