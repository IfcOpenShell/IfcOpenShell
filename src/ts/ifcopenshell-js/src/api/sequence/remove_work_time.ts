// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignRecurrencePattern } from "../../api/sequence/unassign_recurrence_pattern.js";

export function removeWorkTime(file: ifcopenshell.File, workTime: ifcopenshell.EntityInstance): void {
  let recurrencePattern: any;
  if ((recurrencePattern = workTime.RecurrencePattern)) {
    unassignRecurrencePattern(file, recurrencePattern);
  }
  file.remove(workTime);
}
