// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/unassign_pset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function unassignPset(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, pset: ifcopenshell.EntityInstance): void {
  let product: any, productsOccurrences: any, productsTypes: any;
  const isIfc2x3 = (file.schema() === "IFC2X3");
  productsOccurrences = new Set<any>();
  productsTypes = new Set<any>();
  for (product of products) {
    if (product.isA("IfcTypeProduct")) {
      productsTypes.add(product);
    } else {
      productsOccurrences.add(product);
    }
  }
  if ((productsOccurrences?.size ?? 0) > 0) {
    const rels = (isIfc2x3 ? pset.PropertyDefinitionOf : pset.DefinesOccurrence);
    for (const rel of rels) {
      const objs = new Set<any>(rel.RelatedObjects);
      if (!(Array.from<any>(productsOccurrences).map((p: any) => (objs.has(p))).some(Boolean))) {
        continue;
      }
      Array.from<any>(productsOccurrences).forEach((v: any) => objs.delete(v));
      if ((objs?.size ?? 0) > 0) {
        rel.RelatedObjects = Array.from<any>(objs);
      } else {
        const history = rel.OwnerHistory;
        file.remove(rel);
        if (history) {
          util_element.removeDeep2(file, history);
        }
      }
    }
  }
  for (product of productsTypes) {
    const psets = Array.from<any>(product.HasPropertySets);
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(psets, psets.indexOf(pset));
    product.HasPropertySets = ((psets.length > 0) ? psets : null);
  }
}
