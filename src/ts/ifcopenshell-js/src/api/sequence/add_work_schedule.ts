// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_owner_settings from "../../api/owner/settings.js";
import * as api_project_assign_declaration from "../../api/project/assign_declaration.js";
import * as api_root_create_entity from "../../api/root/create_entity.js";
import * as api_sequence_add_date_time from "../../api/sequence/add_date_time.js";
import * as temporal from "../../helpers/temporal.js";

export function addWorkSchedule(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; objectType?: string; startTime?: any; workPlan?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", predefinedType = "NOTDEFINED", objectType = null, startTime = null, workPlan = null, } = options;
  startTime = ((startTime) ? startTime : temporal.Temporal.Now.plainDateTimeISO());
  const workSchedule = api_root_create_entity.createEntity(file, { ifcClass: "IfcWorkSchedule", predefinedType, name });
  workSchedule.CreationDate = api_sequence_add_date_time.addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  const user = api_owner_settings.getUser(file);
  if (user) {
    workSchedule.Creators = [user.ThePerson];
  }
  workSchedule.StartTime = api_sequence_add_date_time.addDateTime(file, startTime);
  if (objectType) {
    workSchedule.ObjectType = objectType;
  }
  if (workPlan) {
    api_aggregate_assign_object.assignObject(file, [workSchedule], workPlan);
  } else if ((file.schema() !== "IFC2X3")) {
    const context = file.byType("IfcContext")[0];
    api_project_assign_declaration.assignDeclaration(file, [workSchedule], context);
  }
  return workSchedule;
}
