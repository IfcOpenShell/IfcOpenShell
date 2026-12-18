// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/unassign_cost_item_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_unassign_control from "../../api/control/unassign_control.js";

export function unassignCostItemQuantity(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(costItem, (products ?? [])); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(costItem: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>): void {
    const quantities = new Set<any>((costItem.CostQuantities ?? []));
    for (const quantity of (costItem.CostQuantities ?? [])) {
      for (const inverse of this.file.getInverse(quantity)) {
        if (!(inverse.isA("IfcElementQuantity"))) {
          continue;
        }
        for (const rel of (inverse.DefinesOccurrence ?? [])) {
          for (const relatedObject of rel.RelatedObjects) {
            if (products.includes(relatedObject)) {
              quantities.delete(quantity);
            }
          }
        }
      }
    }
    costItem.CostQuantities = Array.from<any>(quantities);
    for (const product of products) {
      api_control_unassign_control.unassignControl(this.file, costItem, [product]);
    }
    this.updateCostItemCount(costItem);
  }

  updateCostItemCount(costItem: ifcopenshell.EntityInstance): void {
    if ((costItem.CostQuantities.length === 1)) {
      const quantity = costItem.CostQuantities[0];
      if (quantity.isA("IfcQuantityCount")) {
        let count = 0;
        for (const rel of costItem.Controls) {
          count += rel.RelatedObjects.length;
        }
        if (count) {
          quantity.set(3, count);
        } else {
          this.file.remove(quantity);
        }
      }
    }
  }

}
