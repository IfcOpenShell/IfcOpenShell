// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/assign_product.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { createEntity } from "../../api/root/create_entity.js";

export function assignProduct(file: ifcopenshell.File, relatingProduct: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let rel: any;
  for (rel of (relatingProduct.ReferencedBy ?? [])) {
    if (!(rel.isA("IfcRelAssignsToProduct"))) {
      continue;
    }
    if (rel.RelatedObjects.includes(relatedObject)) {
      return rel;
    }
    const relatedObjects = Array.from<any>(rel.RelatedObjects);
    relatedObjects.push(relatedObject);
    rel.RelatedObjects = relatedObjects;
    return rel;
  }
  rel = createEntity(file, { ifcClass: "IfcRelAssignsToProduct" });
  rel.RelatingProduct = relatingProduct;
  rel.RelatedObjects = [relatedObject];
  return rel;
}
