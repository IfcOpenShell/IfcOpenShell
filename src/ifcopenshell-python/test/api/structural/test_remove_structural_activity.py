# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Ryan Schultz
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

import ifcopenshell.api.group
import ifcopenshell.api.root
import ifcopenshell.api.structural
import test.bootstrap


class TestRemoveStructuralActivity(test.bootstrap.IFC4):
    def test_removing_an_activity_keeps_its_load(self):
        point = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralPointConnection")
        load = ifcopenshell.api.structural.add_structural_load(self.file, ifc_class="IfcStructuralLoadSingleForce")
        group = ifcopenshell.api.structural.add_structural_load_group(self.file)
        activity = ifcopenshell.api.structural.add_structural_activity(
            self.file, ifc_class="IfcStructuralPointAction", applied_load=load, structural_member=point
        )
        other = ifcopenshell.api.structural.add_structural_activity(
            self.file, ifc_class="IfcStructuralPointAction", applied_load=load, structural_member=point
        )
        ifcopenshell.api.group.assign_group(self.file, products=[activity, other], group=group)
        ifcopenshell.api.structural.remove_structural_activity(self.file, activity=activity)
        assert self.file.by_type("IfcStructuralActivity") == (other,)
        rels = self.file.by_type("IfcRelConnectsStructuralActivity")
        assert [r.RelatedStructuralActivity for r in rels] == [other]
        assert group.IsGroupedBy[0].RelatedObjects == (other,)
        assert self.file.by_type("IfcStructuralLoad") == (load,)


class TestRemoveStructuralActivityIFC2X3(test.bootstrap.IFC2X3, TestRemoveStructuralActivity):
    pass


class TestRemoveStructuralActivityConfiguration(test.bootstrap.IFC4):
    def add_configuration(self, values):
        return self.file.createIfcStructuralLoadConfiguration(
            Values=values, Locations=[[float(i)] for i in range(len(values))]
        )

    def add_action(self, applied_load):
        member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcStructuralCurveMember")
        return ifcopenshell.api.structural.add_structural_activity(
            self.file, ifc_class="IfcStructuralCurveAction", applied_load=applied_load, structural_member=member
        )

    def test_removing_an_activity_removes_its_configuration_and_loads(self):
        values = [self.file.createIfcStructuralLoadSingleForce(ForceZ=-i) for i in range(3)]
        activity = self.add_action(self.add_configuration(values))
        ifcopenshell.api.structural.remove_structural_activity(self.file, activity=activity)
        assert self.file.by_type("IfcStructuralLoad") == ()

    def test_a_load_something_else_uses_is_kept(self):
        shared = ifcopenshell.api.structural.add_structural_load(self.file, ifc_class="IfcStructuralLoadSingleForce")
        own = self.file.createIfcStructuralLoadSingleForce()
        other = self.add_action(shared)
        activity = self.add_action(self.add_configuration([shared, own, shared]))
        ifcopenshell.api.structural.remove_structural_activity(self.file, activity=activity)
        assert self.file.by_type("IfcStructuralLoad") == (shared,)
        assert other.AppliedLoad == shared

    def test_a_configuration_another_activity_applies_is_kept(self):
        value = self.file.createIfcStructuralLoadSingleForce()
        configuration = self.add_configuration([value])
        other = self.add_action(configuration)
        activity = self.add_action(configuration)
        ifcopenshell.api.structural.remove_structural_activity(self.file, activity=activity)
        assert set(self.file.by_type("IfcStructuralLoad")) == {configuration, value}
        assert other.AppliedLoad == configuration

    def test_removing_a_load_case_removes_the_configurations_of_its_actions(self):
        load_case = ifcopenshell.api.structural.add_structural_load_case(self.file)
        activities = [
            self.add_action(self.add_configuration([self.file.createIfcStructuralLoadSingleForce()])) for _ in range(2)
        ]
        ifcopenshell.api.group.assign_group(self.file, products=activities, group=load_case)
        ifcopenshell.api.structural.remove_structural_load_case(self.file, load_case=load_case)
        assert self.file.by_type("IfcStructuralLoad") == ()
