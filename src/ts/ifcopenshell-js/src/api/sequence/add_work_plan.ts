// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_settings from "../../api/owner/settings.js";
import * as api_project_assign_declaration from "../../api/project/assign_declaration.js";
import * as api_root_create_entity from "../../api/root/create_entity.js";
import * as api_sequence_add_date_time from "../../api/sequence/add_date_time.js";
import * as temporal from "../../helpers/temporal.js";

export function addWorkPlan(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; startTime?: any; } = {}): ifcopenshell.EntityInstance {
  let { name = null, predefinedType = "NOTDEFINED", startTime = null, } = options;
  startTime = ((startTime) ? startTime : temporal.Temporal.Now.plainDateTimeISO());
  const workPlan = api_root_create_entity.createEntity(file, { ifcClass: "IfcWorkPlan", predefinedType, name });
  workPlan.CreationDate = api_sequence_add_date_time.addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  const user = api_owner_settings.getUser(file);
  if (user) {
    workPlan.Creators = [user.ThePerson];
  }
  workPlan.StartTime = api_sequence_add_date_time.addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  if ((file.schema() !== "IFC2X3")) {
    const context = file.byType("IfcContext")[0];
    api_project_assign_declaration.assignDeclaration(file, [workPlan], context);
  }
  return workPlan;
}
