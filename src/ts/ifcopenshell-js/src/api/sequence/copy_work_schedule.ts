// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/copy_work_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignControl } from "../../api/control/assign_control.js";
import { duplicateTask } from "../../api/sequence/duplicate_task.js";
import { copy } from "../../util/element.js";

export function copyWorkSchedule(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const newSchedule = copy(file, workSchedule);
  for (const rel of workSchedule.Controls) {
    for (const task of rel.RelatedObjects) {
      const duplicatedTasks = duplicateTask(file, task)[1];
      const duplicatedTask = duplicatedTasks[0];
      assignControl(file, newSchedule, [duplicatedTask]);
    }
  }
  return newSchedule;
}
