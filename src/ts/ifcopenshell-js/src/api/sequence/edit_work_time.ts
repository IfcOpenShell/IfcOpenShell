// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_work_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_date from "../../util/date.js";

export function editWorkTime(file: ifcopenshell.File, workTime: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (let [name, value] of Object.entries<any>(attributes)) {
    if (["Start", "StartDate"].includes(name as any)) {
      value = util_date.datetime2ifc(value, "IfcDate");
      workTime.set(4, value);
    } else if (["Finish", "FinishDate"].includes(name as any)) {
      value = util_date.datetime2ifc(value, "IfcDate");
      workTime.set(5, value);
    } else {
      (workTime[name] = value);
    }
  }
}
