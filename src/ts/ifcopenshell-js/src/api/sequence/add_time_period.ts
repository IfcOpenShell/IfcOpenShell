// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_time_period.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";
import { datetime2ifc } from "../../util/date.js";

export function addTimePeriod(file: ifcopenshell.File, recurrencePattern: ifcopenshell.EntityInstance, options: { startTime?: string | temporal.Temporal.PlainTime | null; endTime?: string | temporal.Temporal.PlainTime | null; } = {}): ifcopenshell.EntityInstance {
  let { startTime = null, endTime = null, } = options;
  const timePeriod = file.create("IfcTimePeriod");
  timePeriod.StartTime = datetime2ifc(startTime, "IfcTime");
  timePeriod.EndTime = datetime2ifc(endTime, "IfcTime");
  const timePeriods = Array.from<any>((recurrencePattern.TimePeriods ?? []));
  timePeriods.push(timePeriod);
  recurrencePattern.TimePeriods = timePeriods;
  undefined;
  undefined;
  return timePeriod;
}
