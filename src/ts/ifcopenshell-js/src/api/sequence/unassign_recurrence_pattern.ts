// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/unassign_recurrence_pattern.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function unassignRecurrencePattern(file: ifcopenshell.File, recurrencePattern: ifcopenshell.EntityInstance): void {
  for (const timePeriod of (recurrencePattern.TimePeriods ?? [])) {
    file.remove(timePeriod);
  }
  file.remove(recurrencePattern);
}
