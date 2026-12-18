// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_date_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";
import * as util_date from "../../util/date.js";

export function addDateTime(file: ifcopenshell.File, dt: temporal.Temporal.PlainDateTime): string | ifcopenshell.EntityInstance {
  if ((file.schema() === "IFC2X3")) {
    const ifcDt = file.create("IfcDateAndTime");
    const calendarDateData = util_date.datetime2ifc(dt, "IfcCalendarDate");
    if (!(((calendarDateData !== null && Object.getPrototypeOf(calendarDateData) === Object.prototype)))) throw new Error("AssertionError: isinstance");
    ifcDt.DateComponent = file.create("IfcCalendarDate", { ...calendarDateData });
    const localTimeData = util_date.datetime2ifc(dt, "IfcLocalTime");
    if (!(((localTimeData !== null && Object.getPrototypeOf(localTimeData) === Object.prototype)))) throw new Error("AssertionError: isinstance");
    ifcDt.TimeComponent = file.create("IfcLocalTime", { ...localTimeData });
    return ifcDt;
  }
  const dtStr = util_date.datetime2ifc(dt, "IfcDateTime");
  if (!((typeof dtStr === "string"))) throw new Error("AssertionError: isinstance");
  return dtStr;
}
