// Transpiled from src/ifcopenshell-python/ifcopenshell/api/classification/remove_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function removeReference(file: ifcopenshell.File, reference: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>): void {
  let nonRootedProducts: any, product: any, referenceRels: any, rel: any, relatedObjects: any, rootedProducts: any;
  const isIfc2x3 = (file.schema() === "IFC2X3");
  let productsSet = new Set<any>(products);
  const referenced = util_element.getReferencedElements(reference);
  Array.from<any>(productsSet.difference(referenced)).forEach((v: any) => productsSet.delete(v));
  if (!((productsSet?.size ?? 0) > 0)) {
    return null;
  }
  rootedProducts = new Set<any>();
  nonRootedProducts = new Set<any>();
  for (product of products) {
    if (product.isA("IfcRoot")) {
      rootedProducts.add(product);
    } else {
      nonRootedProducts.add(product);
    }
  }
  if (((nonRootedProducts?.size ?? 0) > 0 && isIfc2x3)) {
    throw new Error(`Cannot add reference to non-IfcRoot element in IFC2X3: ${nonRootedProducts}.`);
  }
  if ((rootedProducts?.size ?? 0) > 0) {
    referenceRels = new Set<any>();
    for (product of rootedProducts) {
      product.HasAssociations.forEach((v: any) => referenceRels.add(v));
    }
    referenceRels = new Set<any>(Array.from<any>(referenceRels).filter((rel: any) => (rel.isA("IfcRelAssociatesClassification") && (rel.RelatingClassification === reference))));
    for (rel of referenceRels) {
      relatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(rootedProducts));
      if ((relatedObjects?.size ?? 0) > 0) {
        rel.RelatedObjects = Array.from<any>(relatedObjects);
        api_owner_update_owner_history.updateOwnerHistory(file, rel);
      } else {
        const history = rel.OwnerHistory;
        file.remove(rel);
        if (history) {
          util_element.removeDeep2(file, history);
        }
      }
    }
  }
  if ((nonRootedProducts?.size ?? 0) > 0) {
    referenceRels = new Set<any>();
    for (product of nonRootedProducts) {
      let rels = ("HasExternalReferences" in Object(product) ? product["HasExternalReferences"] : null);
      if ((rels == null)) {
        rels = ("HasExternalReference" in Object(product) ? product["HasExternalReference"] : []);
      }
      rels.forEach((v: any) => referenceRels.add(v));
    }
    referenceRels = new Set<any>(Array.from<any>(referenceRels).filter((rel: any) => (rel.RelatingReference === reference)));
    for (rel of referenceRels) {
      relatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedResourceObjects)].filter((v: any) => !other.has(v))))(new Set<any>(nonRootedProducts));
      if ((relatedObjects?.size ?? 0) > 0) {
        rel.RelatedResourceObjects = Array.from<any>(relatedObjects);
      } else {
        file.remove(rel);
      }
    }
  }
  const referencedElements = util_element.getReferencedElements(reference);
  if (!((referencedElements?.size ?? 0) > 0)) {
    file.remove(reference);
  }
}
