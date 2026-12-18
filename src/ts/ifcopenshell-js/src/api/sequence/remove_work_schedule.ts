// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_work_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_unassign_object from "../../api/aggregate/unassign_object.js";
import * as api_project_unassign_declaration from "../../api/project/unassign_declaration.js";
import * as api_sequence_remove_task from "../../api/sequence/remove_task.js";
import * as util_element from "../../util/element.js";

export function removeWorkSchedule(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance): void {
  let history: any;
  api_project_unassign_declaration.unassignDeclaration(file, [workSchedule], file.byType("IfcContext")[0]);
  if (workSchedule.Declares.length > 0) {
    for (const rel of workSchedule.Declares) {
      for (const workSchedule_ of rel.RelatedObjects) {
        removeWorkSchedule(file, workSchedule_);
      }
    }
  }
  if (workSchedule.Decomposes.length > 0) {
    api_aggregate_unassign_object.unassignObject(file, [workSchedule]);
  }
  for (const inverse of file.getInverse(workSchedule)) {
    if (inverse.isA("IfcRelDefinesByObject")) {
      if (((inverse.RelatingObject === workSchedule) || (inverse.RelatedObjects.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          util_element.removeDeep2(file, history);
        }
      } else {
        const relatedObjects = Array.from<any>(inverse.RelatedObjects);
        ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(workSchedule));
        inverse.RelatedObjects = relatedObjects;
      }
    } else if (inverse.isA("IfcRelAssignsToControl")) {
      inverse.RelatedObjects.filter((relatedObject: any) => relatedObject.isA("IfcTask")).map((relatedObject: any) => (api_sequence_remove_task.removeTask(file, relatedObject)));
    }
  }
  history = workSchedule.OwnerHistory;
  file.remove(workSchedule);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
