// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_product.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignProduct(file: ifcopenshell.File, relatingProduct: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (relatedObject.HasAssignments.length > 0) {
    for (const assignment of relatedObject.HasAssignments) {
      if ((assignment.isA("IfcRelAssignsToProduct") && (assignment.RelatingProduct === relatingProduct))) {
        return assignment;
      }
    }
  }
  let referencedBy = null;
  if (relatingProduct.ReferencedBy.length > 0) {
    referencedBy = relatingProduct.ReferencedBy[0];
  }
  if (referencedBy) {
    const relatedObjects = Array.from<any>(referencedBy.RelatedObjects);
    relatedObjects.push(relatedObject);
    referencedBy.RelatedObjects = relatedObjects;
    api_owner_update_owner_history.updateOwnerHistory(file, referencedBy);
  } else {
    referencedBy = file.create("IfcRelAssignsToProduct", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": [relatedObject], "RelatingProduct": relatingProduct }) });
  }
  return referencedBy;
}
