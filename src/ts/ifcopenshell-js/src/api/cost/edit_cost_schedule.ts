// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/edit_cost_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editCostSchedule(file: ifcopenshell.File, costSchedule: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (costSchedule[name] = value);
  }
}
