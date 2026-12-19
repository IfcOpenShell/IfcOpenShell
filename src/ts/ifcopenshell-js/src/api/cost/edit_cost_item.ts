// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/edit_cost_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editCostItem(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (costItem[name] = value);
  }
}
