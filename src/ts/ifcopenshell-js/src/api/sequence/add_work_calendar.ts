// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_calendar.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_project_assign_declaration from "../../api/project/assign_declaration.js";
import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addWorkCalendar(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", predefinedType = "NOTDEFINED", } = options;
  const workCalendar = api_root_create_entity.createEntity(file, { ifcClass: "IfcWorkCalendar", predefinedType, name });
  const context = file.byType("IfcContext")[0];
  api_project_assign_declaration.assignDeclaration(file, [workCalendar], context);
  return workCalendar;
}
