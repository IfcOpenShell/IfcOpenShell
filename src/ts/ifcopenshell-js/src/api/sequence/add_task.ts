// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_task.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_assign_control from "../../api/control/assign_control.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addTask(file: ifcopenshell.File, options: { workSchedule?: ifcopenshell.EntityInstance | null; parentTask?: ifcopenshell.EntityInstance | null; name?: string; description?: string; identification?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { workSchedule = null, parentTask = null, name = null, description = null, identification = null, predefinedType = "NOTDEFINED", } = options;
  const task = api_root_create_entity.createEntity(file, { ifcClass: "IfcTask", predefinedType, name });
  if (description) {
    task.Description = description;
  }
  if (identification) {
    task.Identification = identification;
  }
  task.IsMilestone = false;
  if (workSchedule) {
    api_control_assign_control.assignControl(file, workSchedule, [task]);
  } else if (parentTask) {
    const rel = api_nest_assign_object.assignObject(file, [task], parentTask);
    if (((file.schema() !== "IFC2X3") && parentTask.Identification)) {
      if (!(rel)) throw new Error("AssertionError: rel");
      task.Identification = ((parentTask.Identification + ".") + String(rel.RelatedObjects.length));
    }
  }
  return task;
}
