// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_task.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignObject } from "../../api/nest/unassign_object.js";
import { unassignDeclaration } from "../../api/project/unassign_declaration.js";
import { removePset } from "../../api/pset/remove_pset.js";
import { unassignRecurrencePattern } from "../../api/sequence/unassign_recurrence_pattern.js";
import { removeDeep2 } from "../../util/element.js";

export function removeTask(file: ifcopenshell.File, task: ifcopenshell.EntityInstance): void {
  let history: any, relatedObjects: any, rels: any, taskTime: any;
  unassignDeclaration(file, [task], file.byType("IfcContext")[0]);
  if ((taskTime = task.TaskTime)) {
    if (taskTime.isA("IfcTaskTimeRecurring")) {
      unassignRecurrencePattern(file, taskTime.Recurrence);
    }
    file.remove(taskTime);
  }
  if ((rels = task.IsNestedBy).length > 0) {
    const subtasks = rels[0].RelatedObjects;
    unassignObject(file, subtasks);
    for (const task_ of subtasks) {
      removeTask(file, task_);
    }
  }
  if (task.Nests.length > 0) {
    unassignObject(file, [task]);
  }
  for (const inverse of file.getInverse(task)) {
    if (inverse.isA("IfcRelSequence")) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelAssignsToControl")) {
      if (((inverse.RelatingControl === task) || (inverse.RelatedObjects.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      } else {
        relatedObjects = Array.from<any>(inverse.RelatedObjects);
        ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(task));
        inverse.RelatedObjects = relatedObjects;
      }
    } else if (inverse.isA("IfcRelDefinesByProperties")) {
      removePset(file, task, inverse.RelatingPropertyDefinition);
    } else if (inverse.isA("IfcRelAssignsToProcess")) {
      if (((inverse.RelatingProcess === task) || (inverse.RelatedObjects.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelAssignsToProduct")) {
      if (((inverse.RelatingProduct === task) || (inverse.RelatedObjects.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      } else {
        relatedObjects = Array.from<any>(inverse.RelatedObjects);
        ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(task));
        inverse.RelatedObjects = relatedObjects;
      }
    } else if (inverse.isA("IfcRelAssignsToObject")) {
      if (((inverse.RelatingObject === task) || (inverse.RelatedObjects.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      } else {
        relatedObjects = Array.from<any>(inverse.RelatedObjects);
        ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(task));
        inverse.RelatedObjects = relatedObjects;
      }
    } else if (inverse.isA("IfcRelAssignsToProcess")) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    }
  }
  history = task.OwnerHistory;
  file.remove(task);
  if (history) {
    removeDeep2(file, history);
  }
}
