// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_lag_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_cascade_schedule from "../../api/sequence/cascade_schedule.js";
import * as util_date from "../../util/date.js";

export function editLagTime(file: ifcopenshell.File, lagTime: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (let [name, value] of Object.entries<any>(attributes)) {
    if (((name === "LagValue") && (value != null))) {
      if ((typeof value === "number")) {
        value = file.create("IfcRatioMeasure", [value]);
      } else {
        value = file.create("IfcDuration", [util_date.datetime2ifc(value, "IfcDuration")]);
      }
    }
    (lagTime[name] = value);
  }
  for (const rel of Array.from<any>(file.getInverse(lagTime)).filter((r: any) => r.isA("IfcRelSequence"))) {
    api_sequence_cascade_schedule.cascadeSchedule(file, rel.RelatedProcess);
  }
}
