// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject } from "../../api/aggregate/assign_object.js";
import { getUser } from "../../api/owner/settings.js";
import { assignDeclaration } from "../../api/project/assign_declaration.js";
import { createEntity } from "../../api/root/create_entity.js";
import { addDateTime } from "../../api/sequence/add_date_time.js";
import * as temporal from "../../helpers/temporal.js";

export function addWorkSchedule(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; objectType?: string; startTime?: any; workPlan?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", predefinedType = "NOTDEFINED", objectType = null, startTime = null, workPlan = null, } = options;
  startTime = ((startTime) ? startTime : temporal.Temporal.Now.plainDateTimeISO());
  const workSchedule = createEntity(file, { ifcClass: "IfcWorkSchedule", predefinedType, name });
  workSchedule.CreationDate = addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  const user = getUser(file);
  if (user) {
    workSchedule.Creators = [user.ThePerson];
  }
  workSchedule.StartTime = addDateTime(file, startTime);
  if (objectType) {
    workSchedule.ObjectType = objectType;
  }
  if (workPlan) {
    assignObject(file, [workSchedule], workPlan);
  } else if ((file.schema() !== "IFC2X3")) {
    const context = file.byType("IfcContext")[0];
    assignDeclaration(file, [workSchedule], context);
  }
  return workSchedule;
}
