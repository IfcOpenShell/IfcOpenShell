// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/assign_cost_value.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_cost_remove_cost_value from "../../api/cost/remove_cost_value.js";

export function assignCostValue(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance, costRate: ifcopenshell.EntityInstance): void {
  if (costItem.CostValues?.length > 0) {
    costItem.CostValues.map((costValue: any) => (api_cost_remove_cost_value.removeCostValue(file, costItem, costValue)));
  }
  costItem.CostValues = costRate.CostValues;
}
