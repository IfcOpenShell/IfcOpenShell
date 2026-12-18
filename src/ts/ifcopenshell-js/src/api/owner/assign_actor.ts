// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/assign_actor.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignActor(file: ifcopenshell.File, relatingActor: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let rel: any;
  if (relatedObject.HasAssignments.length > 0) {
    for (rel of relatedObject.HasAssignments) {
      if ((rel.isA("IfcRelAssignsToActor") && (rel.RelatingActor === relatingActor))) {
        return rel;
      }
    }
  }
  rel = null;
  if (relatingActor.IsActingUpon.length > 0) {
    rel = relatingActor.IsActingUpon[0];
  }
  if (rel) {
    const relatedObjects = Array.from<any>(rel.RelatedObjects);
    relatedObjects.push(relatedObject);
    rel.RelatedObjects = relatedObjects;
    api_owner_update_owner_history.updateOwnerHistory(file, rel);
  } else {
    rel = file.create("IfcRelAssignsToActor", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": [relatedObject], "RelatingActor": relatingActor }) });
  }
  return rel;
}
