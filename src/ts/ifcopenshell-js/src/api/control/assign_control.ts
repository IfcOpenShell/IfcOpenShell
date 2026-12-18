// Transpiled from src/ifcopenshell-python/ifcopenshell/api/control/assign_control.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignControl(file: ifcopenshell.File, relatingControl: ifcopenshell.EntityInstance, relatedObjects: Array<ifcopenshell.EntityInstance>): ifcopenshell.EntityInstance | null {
  let controls: any, objectsToAssign: any, relatedObjectsNew: any;
  const relatedObjectsSet = new Set<any>(relatedObjects);
  objectsToAssign = new Set<any>();
  const controlAssignments = new Set<any>(relatingControl.Controls);
  if ((controlAssignments?.size ?? 0) > 0) {
    for (const obj of relatedObjectsSet) {
      const existingAssignment = (Array.from<any>(obj.HasAssignments).filter((a: any) => controlAssignments.has(a))[0] ?? null);
      if (existingAssignment) {
        continue;
      }
      objectsToAssign.add(obj);
    }
  } else {
    objectsToAssign = relatedObjectsSet;
  }
  if (!((objectsToAssign?.size ?? 0) > 0)) {
    return null;
  }
  controls = ((r: IteratorResult<any>) => (r.done ? null : r.value))(relatingControl.Controls[Symbol.iterator]().next());
  if (controls) {
    relatedObjectsNew = Array.from<any>(controls.RelatedObjects);
    relatedObjectsNew.push(...(objectsToAssign as any));
    controls.RelatedObjects = Array.from<any>(relatedObjectsNew);
    api_owner_update_owner_history.updateOwnerHistory(file, controls);
  } else {
    controls = file.create("IfcRelAssignsToControl", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": Array.from<any>(objectsToAssign), "RelatingControl": relatingControl }) });
  }
  return controls;
}
