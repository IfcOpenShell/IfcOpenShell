# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2024 Dion Moult <dion@thinkmoult.com>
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

import ifcopenshell.api.cost
import ifcopenshell.guid
import test.bootstrap


class TestRemoveCostItem(test.bootstrap.IFC4):
    def test_remove_a_cost_item(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file, name="Foo", predefined_type="BUDGET")
        item1 = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item1)
        assert not self.file.by_type("IfcCostItem")
        assert not self.file.by_type("IfcRelAssignsToControl")

    def test_remove_a_sub_cost_item(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file, name="Foo", predefined_type="BUDGET")
        item1 = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        item2 = ifcopenshell.api.cost.add_cost_item(self.file, cost_item=item1)
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item2)
        assert self.file.by_type("IfcCostItem") == (item1,)
        assert self.file.by_type("IfcRelAssignsToControl")
        assert not self.file.by_type("IfcRelNests")

    def test_remove_a_parent_cost_item(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file, name="Foo", predefined_type="BUDGET")
        item1 = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        item2 = ifcopenshell.api.cost.add_cost_item(self.file, cost_item=item1)
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item1)
        assert not self.file.by_type("IfcCostItem")
        assert not self.file.by_type("IfcRelAssignsToControl")
        assert not self.file.by_type("IfcRelNests")

    def test_remove_cost_item_keep_rel_for_other_cost_items(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file, name="Foo", predefined_type="BUDGET")
        item1 = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        item2 = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item1)
        assert self.file.by_type("IfcCostItem") == (item2,)
        rel = next(iter(self.file.by_type("IfcRelAssignsToControl")), None)
        assert rel
        assert rel.RelatedObjects == (item2,)


class TestRemoveCostItemIFC4(test.bootstrap.IFC4):
    # IFC2X3 cost items have no CostValues nor CostQuantities
    def test_remove_a_cost_item_purges_its_values_and_quantities(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file)
        item = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=item)
        ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        item.CostQuantities = [self.file.createIfcQuantityCount("Count", None, None, 3.0)]
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item)
        assert not self.file.by_type("IfcCostItem")
        assert not self.file.by_type("IfcCostValue")
        assert not self.file.by_type("IfcQuantityCount")

    def test_remove_a_cost_item_keeps_values_shared_with_another_item(self):
        # Assigning a rate (see assign_cost_value) shares the rate's values with the item
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file)
        rate = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        item = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        value = ifcopenshell.api.cost.add_cost_value(self.file, parent=rate)
        component = ifcopenshell.api.cost.add_cost_value(self.file, parent=value)
        item.CostValues = [value]
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item)
        assert rate.CostValues == (value,)
        assert value.Components == (component,)

    def test_remove_a_cost_item_keeps_quantities_of_its_products(self):
        schedule = ifcopenshell.api.cost.add_cost_schedule(self.file)
        item = ifcopenshell.api.cost.add_cost_item(self.file, cost_schedule=schedule)
        quantity = self.file.createIfcQuantityArea("NetSideArea", None, None, 10.0)
        self.file.createIfcElementQuantity(
            ifcopenshell.guid.new(), None, "Qto_WallBaseQuantities", None, None, [quantity]
        )
        item.CostQuantities = [quantity]
        ifcopenshell.api.cost.remove_cost_item(self.file, cost_item=item)
        assert self.file.by_type("IfcQuantityArea") == (quantity,)


class TestRemoveCostItemIFC2X3(test.bootstrap.IFC2X3, TestRemoveCostItem):
    pass
