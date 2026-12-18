// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/copy_cost_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignControl } from "../../api/control/assign_control.js";
import { unassignControl } from "../../api/control/unassign_control.js";
import { copyCostItem } from "../../api/cost/copy_cost_item.js";
import { copy } from "../../util/element.js";

export function copyCostSchedule(file: ifcopenshell.File, costSchedule: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const newSchedule = copy(file, costSchedule);
  for (const rel of costSchedule.Controls) {
    for (const costItem of rel.RelatedObjects) {
      let duplicatedCostItem = copyCostItem(file, costItem);
      if ((Array.isArray(duplicatedCostItem))) {
        duplicatedCostItem = duplicatedCostItem[0];
      }
      unassignControl(file, costSchedule, [duplicatedCostItem]);
      assignControl(file, newSchedule, [duplicatedCostItem]);
    }
  }
  return newSchedule;
}
