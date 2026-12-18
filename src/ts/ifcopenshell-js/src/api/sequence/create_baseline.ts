// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/create_baseline.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_assign_control from "../../api/control/assign_control.js";
import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as api_sequence_add_work_schedule from "../../api/sequence/add_work_schedule.js";
import * as api_sequence_duplicate_task from "../../api/sequence/duplicate_task.js";
import * as util_sequence from "../../util/sequence.js";

export function createBaseline(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(workSchedule, name);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(workSchedule: ifcopenshell.EntityInstance, name: string): ifcopenshell.EntityInstance {
    let current: any, duplicate: any;
    if ((workSchedule.PredefinedType !== "PLANNED")) {
      throw new Error("Only a PLANNED work schedule can be baselined.");
    }
    const baselineWorkSchedule = api_sequence_add_work_schedule.addWorkSchedule(this.file, { name: (name || workSchedule.Name), predefinedType: "BASELINE" });
    this.createBaselineReference(workSchedule, baselineWorkSchedule);
    for (const summaryTask of util_sequence.getRootTasks(workSchedule)) {
      [current, duplicate] = api_sequence_duplicate_task.duplicateTask(this.file, summaryTask);
      api_control_assign_control.assignControl(this.file, baselineWorkSchedule, [duplicate[0]]);
      for (const [i, task] of Array.from<any>(current).entries()) {
        this.createBaselineReference(task, duplicate[i]);
      }
    }
    return baselineWorkSchedule;
  }

  createBaselineReference(relatingObject: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    let referencedBy = null;
    if (relatingObject.Declares.length > 0) {
      referencedBy = relatingObject.Declares[0];
    }
    if (referencedBy) {
      const relatedObjects = Array.from<any>(referencedBy.RelatedObjects);
      relatedObjects.push(relatedObject);
      referencedBy.RelatedObjects = relatedObjects;
      api_owner_update_owner_history.updateOwnerHistory(this.file, referencedBy);
    } else {
      referencedBy = this.file.create("IfcRelDefinesByObject", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), RelatedObjects: [relatedObject], RelatingObject: relatingObject });
    }
    return referencedBy;
  }

}
