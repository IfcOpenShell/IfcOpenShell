// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_recurrence_pattern.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editRecurrencePattern(file: ifcopenshell.File, recurrencePattern: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (recurrencePattern[name] = value);
  }
  undefined;
  undefined;
}
