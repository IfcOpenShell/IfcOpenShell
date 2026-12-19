// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject } from "../../api/aggregate/assign_object.js";
import { unassignDeclaration } from "../../api/project/unassign_declaration.js";

export function assignWorkPlan(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance, workPlan: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  unassignDeclaration(file, [workSchedule], file.byType("IfcContext")[0]);
  const relAggregates = assignObject(file, [workSchedule], workPlan);
  return relAggregates;
}
