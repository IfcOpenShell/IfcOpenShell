// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_time_period.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";
import * as util_date from "../../util/date.js";

export function addTimePeriod(file: ifcopenshell.File, recurrencePattern: ifcopenshell.EntityInstance, options: { startTime?: string | temporal.Temporal.PlainTime | null; endTime?: string | temporal.Temporal.PlainTime | null; } = {}): ifcopenshell.EntityInstance {
  let { startTime = null, endTime = null, } = options;
  const timePeriod = file.create("IfcTimePeriod");
  timePeriod.StartTime = util_date.datetime2ifc(startTime, "IfcTime");
  timePeriod.EndTime = util_date.datetime2ifc(endTime, "IfcTime");
  const timePeriods = Array.from<any>((recurrencePattern.TimePeriods ?? []));
  timePeriods.push(timePeriod);
  recurrencePattern.TimePeriods = timePeriods;
  undefined;
  undefined;
  return timePeriod;
}
