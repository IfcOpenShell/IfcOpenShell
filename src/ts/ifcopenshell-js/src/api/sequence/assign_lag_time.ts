// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_lag_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_date from "../../util/date.js";

export function assignLagTime(file: ifcopenshell.File, relSequence: ifcopenshell.EntityInstance, lagValue: string, options: { durationType?: string; } = {}): ifcopenshell.EntityInstance {
  let { durationType = "WORKTIME", } = options;
  let currentLagTime: any;
  const duration = file.create("IfcDuration", [util_date.datetime2ifc(lagValue, "IfcDuration")]);
  const lagTime = file.create("IfcLagTime", { DurationType: durationType, LagValue: duration });
  if (relSequence.isA("IfcRelSequence")) {
    if (((currentLagTime = relSequence.TimeLag) && (file.getTotalInverses(currentLagTime) === 1))) {
      file.remove(currentLagTime);
    }
  }
  relSequence.TimeLag = lagTime;
  return lagTime;
}
