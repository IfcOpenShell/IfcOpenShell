// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/add_work_calendar.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignDeclaration } from "../../api/project/assign_declaration.js";
import { createEntity } from "../../api/root/create_entity.js";

export function addWorkCalendar(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", predefinedType = "NOTDEFINED", } = options;
  const workCalendar = createEntity(file, { ifcClass: "IfcWorkCalendar", predefinedType, name });
  const context = file.byType("IfcContext")[0];
  assignDeclaration(file, [workCalendar], context);
  return workCalendar;
}
