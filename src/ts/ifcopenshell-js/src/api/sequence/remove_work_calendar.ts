// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_calendar.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignControl } from "../../api/control/unassign_control.js";
import { unassignDeclaration } from "../../api/project/unassign_declaration.js";
import { removeWorkTime } from "../../api/sequence/remove_work_time.js";
import { removeDeep2 } from "../../util/element.js";

export function removeWorkCalendar(file: ifcopenshell.File, workCalendar: ifcopenshell.EntityInstance): void {
  unassignDeclaration(file, [workCalendar], file.byType("IfcContext")[0]);
  if (workCalendar.Controls.length > 0) {
    for (const rel of workCalendar.Controls) {
      for (const relatedObject of rel.RelatedObjects) {
        unassignControl(file, workCalendar, [relatedObject]);
      }
    }
  }
  for (const workingTime of (workCalendar.WorkingTimes ?? [])) {
    removeWorkTime(file, workingTime);
  }
  for (const exceptionTime of (workCalendar.ExceptionTimes ?? [])) {
    removeWorkTime(file, exceptionTime);
  }
  const history = workCalendar.OwnerHistory;
  file.remove(workCalendar);
  if (history) {
    removeDeep2(file, history);
  }
}
