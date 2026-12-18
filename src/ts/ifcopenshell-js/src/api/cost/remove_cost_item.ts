// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/remove_cost_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeCostItem(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance): void {
  let history: any;
  for (const inverse of file.getInverse(costItem)) {
    if (inverse.isA("IfcRelNests")) {
      if ((inverse.RelatingObject === costItem)) {
        for (const relatedObject of inverse.RelatedObjects) {
          removeCostItem(file, relatedObject);
        }
      } else if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedObjects, [costItem])) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          util_element.removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelAssignsToControl")) {
      if ((inverse.RelatedObjects.length >= 2)) {
        continue;
      }
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  history = costItem.OwnerHistory;
  file.remove(costItem);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
