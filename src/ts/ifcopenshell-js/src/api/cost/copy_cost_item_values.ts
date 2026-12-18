// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/copy_cost_item_values.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_cost_remove_cost_value from "../../api/cost/remove_cost_value.js";
import * as util_element from "../../util/element.js";

export function copyCostItemValues(file: ifcopenshell.File, source: ifcopenshell.EntityInstance, destination: ifcopenshell.EntityInstance): void {
  let costValue: any;
  for (costValue of (destination.CostValues ?? [])) {
    api_cost_remove_cost_value.removeCostValue(file, source, costValue);
  }
  const copiedCostValues = [];
  for (costValue of (source.CostValues ?? [])) {
    copiedCostValues.push(util_element.copyDeep(file, costValue));
  }
  destination.CostValues = copiedCostValues;
}
