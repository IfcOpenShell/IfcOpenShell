// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/remove_cost_item_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeCostItemQuantity(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance, physicalQuantity: ifcopenshell.EntityInstance): void {
  if ((file.getTotalInverses(physicalQuantity) === 1)) {
    file.remove(physicalQuantity);
    return null;
  }
  const quantities = Array.from<any>((costItem.CostQuantities ?? []));
  ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(quantities, quantities.indexOf(physicalQuantity));
  costItem.CostQuantities = quantities;
}
