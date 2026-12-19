// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/edit_cost_item_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editCostItemQuantity(file: ifcopenshell.File, physicalQuantity: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (physicalQuantity[name] = value);
  }
}
