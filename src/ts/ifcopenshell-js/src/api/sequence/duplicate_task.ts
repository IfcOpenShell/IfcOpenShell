// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/duplicate_task.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_nest_unassign_object from "../../api/nest/unassign_object.js";
import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as api_sequence_assign_lag_time from "../../api/sequence/assign_lag_time.js";
import * as api_sequence_assign_sequence from "../../api/sequence/assign_sequence.js";
import * as util_date from "../../util/date.js";
import * as util_element from "../../util/element.js";

export function duplicateTask(file: ifcopenshell.File, task: ifcopenshell.EntityInstance): [Array<ifcopenshell.EntityInstance>, Array<ifcopenshell.EntityInstance>] {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(task);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  current!: Array<ifcopenshell.EntityInstance>;
  duplicate!: Array<ifcopenshell.EntityInstance>;
  execute(task: ifcopenshell.EntityInstance): [Array<ifcopenshell.EntityInstance>, Array<ifcopenshell.EntityInstance>] {
    this.current = [];
    this.duplicate = [];
    this.duplicateTask(task);
    this.copySequenceRelationship();
    return [this.current, this.duplicate];
  }

  duplicateTask(task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    const newTask = util_element.copyDeep(this.file, task);
    this.current.push(task);
    this.duplicate.push(newTask);
    this.copyIndirectAttributes(task, newTask);
    return newTask;
  }

  copyIndirectAttributes(fromElement: ifcopenshell.EntityInstance, toElement: ifcopenshell.EntityInstance): void {
    for (let inverse of this.file.getInverse(fromElement)) {
      if (inverse.isA("IfcRelDefinesByProperties")) {
        inverse = util_element.copy(this.file, inverse);
        inverse.RelatedObjects = [toElement];
        const pset = util_element.copyDeep(this.file, inverse.RelatingPropertyDefinition);
        inverse.RelatingPropertyDefinition = pset;
      } else if ((inverse.isA("IfcRelNests") && (inverse.RelatingObject === fromElement))) {
        const nestedTasks = inverse.RelatedObjects;
        if (nestedTasks.length > 0) {
          const newTasks = [];
          for (const t of nestedTasks) {
            const newTask = this.duplicateTask(t);
            newTasks.push(newTask);
          }
          inverse = util_element.copy(this.file, inverse);
          inverse.RelatingObject = toElement;
          inverse.RelatedObjects = newTasks;
          api_nest_unassign_object.unassignObject(this.file, newTasks);
          api_nest_assign_object.assignObject(this.file, newTasks, toElement);
        }
      } else if ((inverse.isA("IfcRelSequence") && ((inverse.RelatingProcess === fromElement) || (inverse.RelatedProcess === fromElement)))) {
        continue;
      } else if ((inverse.isA("IfcRelAssignsToControl") && inverse.RelatingControl.isA("IfcWorkSchedule"))) {
        continue;
      } else if (inverse.isA("IfcRelDefinesByObject")) {
        continue;
      } else {
        for (const [i, value] of Array.from<any>(inverse.entries().map(([, v]) => v)).entries()) {
          if ((value === fromElement)) {
            const newInverse = util_element.copy(this.file, inverse);
            newInverse.set(i, toElement);
          } else if (((Array.isArray(value) || Array.isArray(value)) && value.includes(fromElement))) {
            const newValue = Array.from<any>(value);
            newValue.push(toElement);
            inverse.set(i, newValue);
          }
        }
      }
    }
  }

  copySequenceRelationship(): void {
    let relatedProcess: any, relatingProcess: any;
    const originalTasks = this.current;
    const duplicatedTasks = this.duplicate;
    for (const [i, originalTask] of Array.from<any>(originalTasks).entries()) {
      for (const inverse of this.file.getInverse(originalTask)) {
        if ((inverse.isA("IfcRelSequence") && ((inverse.RelatingProcess === originalTask) || (inverse.RelatedProcess === originalTask)))) {
          const originalTaskIndex = originalTasks.indexOf(originalTask);
          const duplicatedTask = duplicatedTasks[originalTaskIndex];
          [relatingProcess, relatedProcess] = [null, null];
          if ((inverse.RelatingProcess === originalTask)) {
            relatingProcess = duplicatedTask;
          } else {
            relatedProcess = duplicatedTask;
          }
          if (originalTasks.includes(inverse.RelatedProcess)) {
            const relatedProcessIndex = originalTasks.indexOf(inverse.RelatedProcess);
            relatedProcess = duplicatedTasks[relatedProcessIndex];
          } else {
            relatedProcess = inverse.RelatedProcess;
          }
          if (originalTasks.includes(inverse.RelatingProcess)) {
            const relatingProcessIndex = originalTasks.indexOf(inverse.RelatingProcess);
            relatingProcess = duplicatedTasks[relatingProcessIndex];
          } else {
            relatingProcess = inverse.RelatingProcess;
          }
          if ((relatingProcess && relatedProcess)) {
            const rel = api_sequence_assign_sequence.assignSequence(this.file, relatingProcess, relatedProcess, { sequenceType: inverse.SequenceType });
            if (inverse.TimeLag) {
              api_sequence_assign_lag_time.assignLagTime(this.file, rel, (inverse.TimeLag.LagValue ? util_date.ifc2datetime(inverse.TimeLag.LagValue.wrappedValue) : null), { durationType: inverse.TimeLag.DurationType });
            }
          }
        }
      }
    }
  }

  createObjectReference(relatingObject: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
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
      referencedBy = this.file.create("IfcRelDefinesByObject", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(this.file), "RelatedObjects": [relatedObject], "RelatingObject": relatingObject }) });
    }
    return referencedBy;
  }

}
