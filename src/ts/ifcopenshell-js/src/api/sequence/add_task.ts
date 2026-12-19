// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_task.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignControl } from "../../api/control/assign_control.js";
import { assignObject } from "../../api/nest/assign_object.js";
import { createEntity } from "../../api/root/create_entity.js";

export function addTask(file: ifcopenshell.File, options: { workSchedule?: ifcopenshell.EntityInstance | null; parentTask?: ifcopenshell.EntityInstance | null; name?: string; description?: string; identification?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { workSchedule = null, parentTask = null, name = null, description = null, identification = null, predefinedType = "NOTDEFINED", } = options;
  const task = createEntity(file, { ifcClass: "IfcTask", predefinedType, name });
  if (description) {
    task.Description = description;
  }
  if (identification) {
    task.Identification = identification;
  }
  task.IsMilestone = false;
  if (workSchedule) {
    assignControl(file, workSchedule, [task]);
  } else if (parentTask) {
    const rel = assignObject(file, [task], parentTask);
    if (((file.schema() !== "IFC2X3") && parentTask.Identification)) {
      if (!(rel)) throw new Error("AssertionError: rel");
      task.Identification = ((parentTask.Identification + ".") + String(rel.RelatedObjects.length));
    }
  }
  return task;
}
