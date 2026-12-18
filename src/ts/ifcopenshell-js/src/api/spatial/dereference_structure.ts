// Transpiled from src/ifcopenshell-python/ifcopenshell/api/spatial/dereference_structure.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function dereferenceStructure(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, relatingStructure: ifcopenshell.EntityInstance): void {
  const productsSet = new Set<any>(products);
  for (const rel of relatingStructure.ReferencesElements) {
    let relatedElements = new Set<any>(rel.RelatedElements);
    if (!((relatedElements.intersection(productsSet)?.size ?? 0) > 0)) {
      continue;
    }
    relatedElements = ((other: Set<any>) => new Set<any>([...relatedElements].filter((v: any) => !other.has(v))))(new Set<any>(productsSet));
    if ((relatedElements?.size ?? 0) > 0) {
      rel.RelatedElements = Array.from<any>(relatedElements);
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
