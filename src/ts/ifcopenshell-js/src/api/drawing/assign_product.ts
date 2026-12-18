// Transpiled from src/ifcopenshell-python/ifcopenshell/api/drawing/assign_product.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignProduct(file: ifcopenshell.File, relatingProduct: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let grids: any, rel: any;
  if (relatingProduct.isA("IfcGridAxis")) {
    const axis = relatingProduct;
    let grid = null;
    for (const attribute of ["PartOfW", "PartOfV", "PartOfU"]) {
      grids = (attribute in Object(axis) ? axis[attribute] : []);
      if (grids.length > 0) {
        grid = grids[0];
        break;
      }
    }
    for (rel of (grid.ReferencedBy ?? [])) {
      if (((rel.Name === axis.AxisTag) && rel.RelatedObjects.includes(relatedObject))) {
        return null;
      }
    }
    return file.create("IfcRelAssignsToProduct", { GlobalId: ifcopenshell.guid.new(), Name: axis.AxisTag, OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatedObjects: [relatedObject], RelatingProduct: grid });
  }
  if (relatedObject.HasAssignments.length > 0) {
    for (rel of relatedObject.HasAssignments) {
      if ((rel.isA("IfcRelAssignsToProduct") && (rel.RelatingProduct === relatingProduct))) {
        return null;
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
    referencedBy = file.create("IfcRelAssignsToProduct", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatedObjects: [relatedObject], RelatingProduct: relatingProduct });
  }
  return referencedBy;
}
