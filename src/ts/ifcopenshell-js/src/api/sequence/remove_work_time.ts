// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_unassign_recurrence_pattern from "../../api/sequence/unassign_recurrence_pattern.js";

export function removeWorkTime(file: ifcopenshell.File, workTime: ifcopenshell.EntityInstance): void {
  let recurrencePattern: any;
  if ((recurrencePattern = workTime.RecurrencePattern)) {
    api_sequence_unassign_recurrence_pattern.unassignRecurrencePattern(file, recurrencePattern);
  }
  file.remove(workTime);
}
