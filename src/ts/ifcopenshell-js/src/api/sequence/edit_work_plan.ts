// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_date from "../../util/date.js";

export function editWorkPlan(file: ifcopenshell.File, workPlan: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (let [name, value] of Object.entries<any>(attributes)) {
    if ((value != null)) {
      if ((name.includes("Date") || name.includes("Time"))) {
        value = util_date.datetime2ifc(value, "IfcDateTime");
      } else if (((name === "Duration") || (name === "TotalFloat"))) {
        value = util_date.datetime2ifc(value, "IfcDuration");
      }
    }
    (workPlan[name] = value);
  }
}
