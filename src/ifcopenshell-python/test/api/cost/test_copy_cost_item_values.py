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
import test.bootstrap


class TestCopyCostItemValues(test.bootstrap.IFC4):
    def setup_items(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file)
        source = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        destination = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=source)
        ifcopenshell.api.cost.edit_cost_value(self.file, cost_value=value, attributes={"AppliedValue": 5.0})
        return source, destination

    def test_copying_values(self):
        source, destination = self.setup_items()
        ifcopenshell.api.cost.copy_cost_item_values(self.file, source=source, destination=destination)
        (copy,) = destination.CostValues
        assert copy != source.CostValues[0]
        assert copy.AppliedValue.wrappedValue == 5.0

    def test_copying_values_replaces_the_previous_ones(self):
        source, destination = self.setup_items()
        old = ifcopenshell.api.cost.add_cost_value(self.file, parent=destination)
        ifcopenshell.api.cost.add_cost_value(self.file, parent=old)
        ifcopenshell.api.cost.copy_cost_item_values(self.file, source=source, destination=destination)
        (copy,) = destination.CostValues
        assert copy.AppliedValue.wrappedValue == 5.0
        assert set(self.file.by_type("IfcCostValue")) == {source.CostValues[0], copy}

    def test_copying_values_over_values_shared_with_another_item(self):
        source, destination = self.setup_items()
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file, predefined_type="SCHEDULEOFRATES")
        rate = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        shared = ifcopenshell.api.cost.add_cost_value(self.file, parent=rate)
        destination.CostValues = [shared]
        ifcopenshell.api.cost.copy_cost_item_values(self.file, source=source, destination=destination)
        assert rate.CostValues == (shared,)
        (copy,) = destination.CostValues
        assert copy.AppliedValue.wrappedValue == 5.0
