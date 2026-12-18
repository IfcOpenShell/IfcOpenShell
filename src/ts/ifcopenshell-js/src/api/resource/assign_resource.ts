// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/assign_resource.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignResource(file: ifcopenshell.File, relatingResource: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (relatedObject.HasAssignments.length > 0) {
    for (const assignment of relatedObject.HasAssignments) {
      if ((assignment.isA("IfcRelAssignsToResource") && (assignment.RelatingResource === relatingResource))) {
        return assignment;
      }
    }
  }
  let resourceOf = null;
  if (relatingResource.ResourceOf.length > 0) {
    resourceOf = relatingResource.ResourceOf[0];
  }
  if (resourceOf) {
    const relatedObjects = Array.from<any>(resourceOf.RelatedObjects);
    relatedObjects.push(relatedObject);
    resourceOf.RelatedObjects = relatedObjects;
    api_owner_update_owner_history.updateOwnerHistory(file, resourceOf);
  } else {
    resourceOf = file.create("IfcRelAssignsToResource", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": [relatedObject], "RelatingResource": relatingResource }) });
  }
  return resourceOf;
}
