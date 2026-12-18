// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_work_calendar.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editWorkCalendar(file: ifcopenshell.File, workCalendar: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (workCalendar[name] = value);
  }
}
