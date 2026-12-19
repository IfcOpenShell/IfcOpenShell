// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_task_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addTaskTime(file: ifcopenshell.File, task: ifcopenshell.EntityInstance, options: { isRecurring?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { isRecurring = false, } = options;
  let taskTime: any;
  if (isRecurring) {
    taskTime = file.create("IfcTaskTimeRecurring");
  } else {
    taskTime = file.create("IfcTaskTime");
  }
  task.TaskTime = taskTime;
  return taskTime;
}
