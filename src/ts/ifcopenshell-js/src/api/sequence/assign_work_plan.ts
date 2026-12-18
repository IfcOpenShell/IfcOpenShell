// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_project_unassign_declaration from "../../api/project/unassign_declaration.js";

export function assignWorkPlan(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance, workPlan: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  api_project_unassign_declaration.unassignDeclaration(file, [workSchedule], file.byType("IfcContext")[0]);
  const relAggregates = api_aggregate_assign_object.assignObject(file, [workSchedule], workPlan);
  return relAggregates;
}
