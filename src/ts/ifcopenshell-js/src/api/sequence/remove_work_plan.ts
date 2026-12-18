// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignObject } from "../../api/aggregate/unassign_object.js";
import { unassignDeclaration } from "../../api/project/unassign_declaration.js";
import { removeDeep2 } from "../../util/element.js";

export function removeWorkPlan(file: ifcopenshell.File, workPlan: ifcopenshell.EntityInstance): void {
  unassignDeclaration(file, [workPlan], file.byType("IfcContext")[0]);
  const relatedObjects = Array.from<any>(workPlan.IsDecomposedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).map((obj: any) => (obj)));
  if (relatedObjects.length > 0) {
    unassignObject(file, relatedObjects);
  }
  const history = workPlan.OwnerHistory;
  file.remove(workPlan);
  if (history) {
    removeDeep2(file, history);
  }
}
