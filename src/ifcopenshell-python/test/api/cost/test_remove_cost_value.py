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

import ifcopenshell.api.cost
import ifcopenshell.api.resource
import ifcopenshell.api.root
import ifcopenshell.api.unit
import test.bootstrap


class TestRemoveCostValue(test.bootstrap.IFC4):
    def setup_item(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file)
        return ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)

    def add_unit_basis(self, value, unit):
        value.UnitBasis = self.file.createIfcMeasureWithUnit(self.file.createIfcAreaMeasure(2.0), unit)

    def test_removing_a_value_from_a_cost_item(self):
        item = self.setup_item()
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=item, cost_value=value)
        assert item.CostValues is None
        assert not self.file.by_type("IfcCostValue")

    def test_removing_a_value_from_a_construction_resource(self):
        ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        resource = ifcopenshell.api.resource.add_resource(self.file, ifc_class="IfcCrewResource")
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=resource)
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=resource, cost_value=value)
        assert resource.BaseCosts is None
        assert not self.file.by_type("IfcCostValue")

    def test_removing_a_component_from_a_value(self):
        item = self.setup_item()
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        component1 = ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        component2 = ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=value, cost_value=component1)
        assert value.Components == (component2,)
        assert set(self.file.by_type("IfcCostValue")) == {value, component2}

    def test_removing_a_value_purges_its_components_and_unit_basis(self):
        ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        unit = ifcopenshell.api.unit.add_si_unit(self.file, unit_type="AREAUNIT")
        ifcopenshell.api.unit.assign_unit(self.file, units=[unit])
        item = self.setup_item()
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        component = ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        ifcopenshell.api.cost.add_cost_value(self.file, parent=component)
        self.add_unit_basis(value, unit)
        self.add_unit_basis(component, unit)
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=item, cost_value=value)
        assert item.CostValues is None
        assert not self.file.by_type("IfcCostValue")
        assert not self.file.by_type("IfcMeasureWithUnit")
        assert self.file.by_type("IfcSIUnit") == (unit,)

    def test_removing_a_value_keeps_its_units_even_if_unused(self):
        item = self.setup_item()
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        hour = ifcopenshell.api.unit.add_context_dependent_unit(self.file, name="h", unit_type="TIMEUNIT")
        euro = self.file.createIfcMonetaryUnit("EUR")
        value.UnitBasis = self.file.createIfcMeasureWithUnit(self.file.createIfcTimeMeasure(1.0), hour)
        component = ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        component.UnitBasis = self.file.createIfcMeasureWithUnit(self.file.createIfcMonetaryMeasure(1.0), euro)
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=item, cost_value=value)
        assert not self.file.by_type("IfcCostValue")
        assert not self.file.by_type("IfcMeasureWithUnit")
        assert self.file.by_type("IfcContextDependentUnit") == (hour,)
        assert self.file.by_type("IfcMonetaryUnit") == (euro,)
        assert self.file.by_type("IfcDimensionalExponents")

    def test_removing_a_value_shared_with_another_item_only_unassigns_it(self):
        # Assigning a rate (see assign_cost_value) shares the rate's values with the item
        rate = self.setup_item()
        item = self.setup_item()
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=rate)
        component = ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        item.CostValues = [value]
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=item, cost_value=value)
        assert item.CostValues is None
        assert rate.CostValues == (value,)
        assert value.Components == (component,)

    def test_removing_a_value_keeps_a_component_shared_with_another_value(self):
        item = self.setup_item()
        value1 = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        value2 = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        shared = ifcopenshell.api.cost.add_cost_value(self.file, parent=value1)
        value2.Components = [shared]
        ifcopenshell.api.cost.remove_cost_value(self.file, parent=item, cost_value=value1)
        assert item.CostValues == (value2,)
        assert value2.Components == (shared,)
        assert set(self.file.by_type("IfcCostValue")) == {value2, shared}
