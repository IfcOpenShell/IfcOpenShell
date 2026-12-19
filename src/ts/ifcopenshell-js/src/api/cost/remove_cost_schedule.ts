// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/remove_cost_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeCostItem } from "../../api/cost/remove_cost_item.js";
import { removeDeep2 } from "../../util/element.js";

export function removeCostSchedule(file: ifcopenshell.File, costSchedule: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(costSchedule)) {
    if (inverse.isA("IfcRelAssignsToControl")) {
      inverse.RelatedObjects.filter((relatedObject: any) => relatedObject.isA("IfcCostItem")).map((relatedObject: any) => (removeCostItem(file, relatedObject)));
    }
  }
  const history = costSchedule.OwnerHistory;
  file.remove(costSchedule);
  if (history) {
    removeDeep2(file, history);
  }
}
