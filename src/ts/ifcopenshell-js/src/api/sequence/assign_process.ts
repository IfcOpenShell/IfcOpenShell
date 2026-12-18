// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_process.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignProcess(file: ifcopenshell.File, relatingProcess: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (relatedObject.HasAssignments.length > 0) {
    for (const assignment of relatedObject.HasAssignments) {
      if ((assignment.isA("IfcRelAssignsToProcess") && (assignment.RelatingProcess === relatingProcess))) {
        return null;
      }
    }
  }
  let operatesOn = null;
  if (relatingProcess.OperatesOn.length > 0) {
    operatesOn = relatingProcess.OperatesOn[0];
  }
  if (operatesOn) {
    const relatedObjects = Array.from<any>(operatesOn.RelatedObjects);
    relatedObjects.push(relatedObject);
    operatesOn.RelatedObjects = relatedObjects;
    api_owner_update_owner_history.updateOwnerHistory(file, operatesOn);
  } else {
    operatesOn = file.create("IfcRelAssignsToProcess", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": [relatedObject], "RelatingProcess": relatingProcess }) });
  }
  return operatesOn;
}
