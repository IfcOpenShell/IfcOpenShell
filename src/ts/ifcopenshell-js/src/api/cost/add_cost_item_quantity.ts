// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/add_cost_item_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addCostItemQuantity(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcQuantityCount", } = options;
  const quantity = file.create(ifcClass, { Name: "Unnamed" });
  if ((ifcClass === "IfcQuantityCount")) {
    let count = 0;
    for (const rel of costItem.Controls) {
      count += rel.RelatedObjects.length;
    }
    quantity.set(3, count);
  } else {
    quantity.set(3, 0.0);
  }
  const quantities = Array.from<any>((costItem.CostQuantities ?? []));
  quantities.push(quantity);
  costItem.CostQuantities = quantities;
  return quantity;
}
