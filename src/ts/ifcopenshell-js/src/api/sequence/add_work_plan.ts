// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getUser } from "../../api/owner/settings.js";
import { assignDeclaration } from "../../api/project/assign_declaration.js";
import { createEntity } from "../../api/root/create_entity.js";
import { addDateTime } from "../../api/sequence/add_date_time.js";
import * as temporal from "../../helpers/temporal.js";

export function addWorkPlan(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; startTime?: any; } = {}): ifcopenshell.EntityInstance {
  let { name = null, predefinedType = "NOTDEFINED", startTime = null, } = options;
  startTime = ((startTime) ? startTime : temporal.Temporal.Now.plainDateTimeISO());
  const workPlan = createEntity(file, { ifcClass: "IfcWorkPlan", predefinedType, name });
  workPlan.CreationDate = addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  const user = getUser(file);
  if (user) {
    workPlan.Creators = [user.ThePerson];
  }
  workPlan.StartTime = addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  if ((file.schema() !== "IFC2X3")) {
    const context = file.byType("IfcContext")[0];
    assignDeclaration(file, [workPlan], context);
  }
  return workPlan;
}
