// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/copy_cost_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_assign_control from "../../api/control/assign_control.js";
import * as api_control_unassign_control from "../../api/control/unassign_control.js";
import * as api_cost_copy_cost_item from "../../api/cost/copy_cost_item.js";
import * as util_element from "../../util/element.js";

export function copyCostSchedule(file: ifcopenshell.File, costSchedule: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const newSchedule = util_element.copy(file, costSchedule);
  for (const rel of costSchedule.Controls) {
    for (const costItem of rel.RelatedObjects) {
      let duplicatedCostItem = api_cost_copy_cost_item.copyCostItem(file, costItem);
      if ((Array.isArray(duplicatedCostItem))) {
        duplicatedCostItem = duplicatedCostItem[0];
      }
      api_control_unassign_control.unassignControl(file, costSchedule, [duplicatedCostItem]);
      api_control_assign_control.assignControl(file, newSchedule, [duplicatedCostItem]);
    }
  }
  return newSchedule;
}
