// Transpiled from src/ifcopenshell-python/ifcopenshell/api/aggregate/unassign_object.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignObject(file: ifcopenshell.File, products: any): void {
  let rel: any;
  const settings: any = ({ "products": products });
  products = new Set<any>(settings["products"]);
  const rels = new Set<any>(Array.from<any>(products).filter((product: any) => (rel = (Array.from<any>(product.Decomposes).filter((rel: any) => rel.isA("IfcRelAggregates"))[0] ?? null))).map((product: any) => (rel)));
  for (rel of rels) {
    const relatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(products));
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
