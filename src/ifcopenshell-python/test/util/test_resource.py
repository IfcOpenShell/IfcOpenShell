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

from datetime import timedelta

import ifcopenshell
import ifcopenshell.api.cost
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.sequence
import ifcopenshell.api.unit
import ifcopenshell.util.resource as subject
import test.bootstrap


class TestResource(test.bootstrap.IFC4):
    def test_productivity_and_parent_inheritance(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Project"
        )
        parent_crew = ifcopenshell.api.sequence.add_work_schedule  # keep file clean
        del parent_crew
        parent = ifc_file.createIfcCrewResource(Name="Crew")
        child = ifc_file.createIfcLaborResource(Name="Mason")
        ifc_file.createIfcRelNests(
            GlobalId=ifcopenshell.guid.new(),
            RelatingObject=parent,
            RelatedObjects=[child],
        )

        assert subject.get_productivity(child) is None
        assert subject.get_parent_productivity(child) is None
        assert subject.get_nested_resources(parent) == [child]

        pset = ifcopenshell.api.pset.add_pset(
            ifc_file, product=parent, name="EPset_Productivity"
        )
        ifcopenshell.api.pset.edit_pset(
            ifc_file,
            pset=pset,
            properties={
                "BaseQuantityConsumed": "PT8H",
                "BaseQuantityProducedValue": 4.0,
                "BaseQuantityProducedName": "NetArea",
            },
        )

        inherited = subject.get_productivity(child, should_inherit=True)
        assert inherited is not None
        assert subject.get_productivity(child, should_inherit=False) is None
        assert subject.get_unit_consumed(inherited) == timedelta(hours=8)
        assert subject.get_quantity_produced(inherited) == 4.0
        assert subject.get_quantity_produced_name(inherited) == "NetArea"

    def test_task_assignments_parametric_products_and_required_work(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        resource = ifc_file.createIfcConstructionMaterialResource(Name="Concrete")
        task = ifc_file.createIfcTask(Name="PourSlab")
        wall = ifc_file.createIfcWall(Name="SlabWall")

        pset = ifcopenshell.api.pset.add_pset(
            ifc_file, product=resource, name="EPset_Productivity"
        )
        ifcopenshell.api.pset.edit_pset(
            ifc_file,
            pset=pset,
            properties={
                "BaseQuantityConsumed": "PT4H",
                "BaseQuantityProducedValue": 2.0,
                "BaseQuantityProducedName": "NetVolume",
            },
        )
        qset = ifcopenshell.api.pset.add_qto(
            ifc_file, product=wall, name="Qto_WallBaseQuantities"
        )
        ifcopenshell.api.pset.edit_qto(
            ifc_file, qto=qset, properties={"NetVolume": 10.0}
        )

        ifc_file.createIfcRelAssignsToProcess(
            GlobalId=ifcopenshell.guid.new(),
            RelatingProcess=task,
            RelatedObjects=[resource],
        )
        ifc_file.createIfcRelAssignsToProduct(
            GlobalId=ifcopenshell.guid.new(),
            RelatingProduct=wall,
            RelatedObjects=[task],
        )

        assert subject.get_task_assignments(resource) == task
        assert subject.get_parametric_resource_products(resource) == [wall]
        assert subject.get_total_quantity_produced(resource, "NetVolume") == 10.0
        assert subject.get_total_quantity_produced(resource, "Count") == 1.0
        assert subject.get_resource_required_work(resource) == "PT20.0H"

    def test_cost_parent_cost_and_quantity(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Project"
        )
        ifcopenshell.api.unit.assign_unit(
            ifc_file, length={"is_metric": True, "raw": "METERS"}
        )
        parent = ifc_file.createIfcCrewResource(Name="ParentCrew")
        child = ifc_file.createIfcLaborResource(Name="ChildWorker")
        ifc_file.createIfcRelNests(
            GlobalId=ifcopenshell.guid.new(),
            RelatingObject=parent,
            RelatedObjects=[child],
        )

        assert subject.get_cost(parent) == (None, None)
        assert subject.get_parent_cost(child) == (None, None)
        assert subject.get_quantity(child) == 1.0

        cost_value = ifcopenshell.api.cost.add_cost_value(ifc_file, parent=parent)
        ifcopenshell.api.cost.edit_cost_value(
            ifc_file, cost_value=cost_value, attributes={"AppliedValue": 250.0}
        )
        assert subject.get_cost(parent) == (250.0, None)
        assert subject.get_parent_cost(child) == (250.0, None)

        qty = ifc_file.createIfcQuantityVolume(Name="Volume", VolumeValue=12.5)
        child.BaseQuantity = qty
        assert subject.get_quantity(child) == 12.5

        usage = ifc_file.createIfcResourceTime(ScheduleWork="PT6H")
        child.Usage = usage
        assert subject.get_quantity(child) == 6.0
