// Transpiled from src/ifcopenshell-python/ifcopenshell/api/spatial/unassign_container.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignContainer(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>): void {
  let rel: any;
  const productsSet = new Set<any>(products);
  const rels = new Set<any>(Array.from<any>(productsSet).filter((product: any) => (rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(product.ContainedInStructure[Symbol.iterator]().next()))).map((product: any) => (rel)));
  for (rel of rels) {
    const relatedElements = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedElements)].filter((v: any) => !other.has(v))))(new Set<any>(productsSet));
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
