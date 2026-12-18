// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_recurrence_pattern.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function assignRecurrencePattern(file: ifcopenshell.File, parent: ifcopenshell.EntityInstance, options: { recurrenceType?: string; } = {}): ifcopenshell.EntityInstance {
  let { recurrenceType = "WEEKLY", } = options;
  let oldRecurrence: any, recurrenceOld: any;
  const recurrence = file.create("IfcRecurrencePattern", [recurrenceType]);
  if (parent.isA("IfcWorkTime")) {
    if (((oldRecurrence = parent.RecurrencePattern) && (file.getTotalInverses(oldRecurrence) === 1))) {
      file.remove(oldRecurrence);
    }
    parent.RecurrencePattern = recurrence;
  } else if (parent.isA("IfcTaskTimeRecurring")) {
    if (((recurrenceOld = parent.Recurrence) && (file.getTotalInverses(recurrenceOld) === 1))) {
      file.remove(recurrenceOld);
    }
    parent.Recurrence = recurrence;
  }
  return recurrence;
}
