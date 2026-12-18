// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_plan.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_unassign_object from "../../api/aggregate/unassign_object.js";
import * as api_project_unassign_declaration from "../../api/project/unassign_declaration.js";
import * as util_element from "../../util/element.js";

export function removeWorkPlan(file: ifcopenshell.File, workPlan: ifcopenshell.EntityInstance): void {
  api_project_unassign_declaration.unassignDeclaration(file, [workPlan], file.byType("IfcContext")[0]);
  const relatedObjects = Array.from<any>(workPlan.IsDecomposedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).map((obj: any) => (obj)));
  if (relatedObjects.length > 0) {
    api_aggregate_unassign_object.unassignObject(file, relatedObjects);
  }
  const history = workPlan.OwnerHistory;
  file.remove(workPlan);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
