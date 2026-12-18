// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/copy_work_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_assign_control from "../../api/control/assign_control.js";
import * as api_sequence_duplicate_task from "../../api/sequence/duplicate_task.js";
import * as util_element from "../../util/element.js";

export function copyWorkSchedule(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const newSchedule = util_element.copy(file, workSchedule);
  for (const rel of workSchedule.Controls) {
    for (const task of rel.RelatedObjects) {
      const duplicatedTasks = api_sequence_duplicate_task.duplicateTask(file, task)[1];
      const duplicatedTask = duplicatedTasks[0];
      api_control_assign_control.assignControl(file, newSchedule, [duplicatedTask]);
    }
  }
  return newSchedule;
}
