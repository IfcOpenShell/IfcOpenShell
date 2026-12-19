// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_lag_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { cascadeSchedule } from "../../api/sequence/cascade_schedule.js";
import { datetime2ifc } from "../../util/date.js";

export function editLagTime(file: ifcopenshell.File, lagTime: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (let [name, value] of Object.entries<any>(attributes)) {
    if (((name === "LagValue") && (value != null))) {
      if ((typeof value === "number")) {
        value = file.create("IfcRatioMeasure", [value]);
      } else {
        value = file.create("IfcDuration", [datetime2ifc(value, "IfcDuration")]);
      }
    }
    (lagTime[name] = value);
  }
  for (const rel of Array.from<any>(file.getInverse(lagTime)).filter((r: any) => r.isA("IfcRelSequence"))) {
    cascadeSchedule(file, rel.RelatedProcess);
  }
}
