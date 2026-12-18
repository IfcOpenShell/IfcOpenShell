// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/unassign_document.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignDocument(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, document: ifcopenshell.EntityInstance): void {
  let referenceRels: any, rel: any;
  referenceRels = new Set<any>();
  const productsSet = new Set<any>(products);
  for (const product of productsSet) {
    product.HasAssociations.forEach((v: any) => referenceRels.add(v));
  }
  referenceRels = new Set<any>(Array.from<any>(referenceRels).filter((rel: any) => (rel.isA("IfcRelAssociatesDocument") && (rel.RelatingDocument === document))));
  for (rel of referenceRels) {
    const relatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(productsSet));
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
