// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type TIME_TYPE = "WorkingTimes" | "ExceptionTimes";

export function addWorkTime(file: ifcopenshell.File, workCalendar: ifcopenshell.EntityInstance, options: { timeType?: string; } = {}): ifcopenshell.EntityInstance {
  let { timeType = "WorkingTimes", } = options;
  const workTime = file.create("IfcWorkTime");
  if ((timeType === "WorkingTimes")) {
    const workingTimes = Array.from<any>((workCalendar.WorkingTimes ?? []));
    workingTimes.push(workTime);
    workCalendar.WorkingTimes = workingTimes;
  } else if ((timeType === "ExceptionTimes")) {
    const exceptionTimes = Array.from<any>((workCalendar.ExceptionTimes ?? []));
    exceptionTimes.push(workTime);
    workCalendar.ExceptionTimes = exceptionTimes;
  }
  return workTime;
}
