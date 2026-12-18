// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_calendar.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_unassign_control from "../../api/control/unassign_control.js";
import * as api_project_unassign_declaration from "../../api/project/unassign_declaration.js";
import * as api_sequence_remove_work_time from "../../api/sequence/remove_work_time.js";
import * as util_element from "../../util/element.js";

export function removeWorkCalendar(file: ifcopenshell.File, workCalendar: ifcopenshell.EntityInstance): void {
  api_project_unassign_declaration.unassignDeclaration(file, [workCalendar], file.byType("IfcContext")[0]);
  if (workCalendar.Controls.length > 0) {
    for (const rel of workCalendar.Controls) {
      for (const relatedObject of rel.RelatedObjects) {
        api_control_unassign_control.unassignControl(file, workCalendar, [relatedObject]);
      }
    }
  }
  for (const workingTime of (workCalendar.WorkingTimes ?? [])) {
    api_sequence_remove_work_time.removeWorkTime(file, workingTime);
  }
  for (const exceptionTime of (workCalendar.ExceptionTimes ?? [])) {
    api_sequence_remove_work_time.removeWorkTime(file, exceptionTime);
  }
  const history = workCalendar.OwnerHistory;
  file.remove(workCalendar);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
