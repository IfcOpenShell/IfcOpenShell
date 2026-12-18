// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/assign_pset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";

export function assignPset(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, pset: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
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
  let rel = null;
  if ((productsOccurrences?.size ?? 0) > 0) {
    const rels = (isIfc2x3 ? pset.PropertyDefinitionOf : pset.DefinesOccurrence);
    rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(rels[Symbol.iterator]().next());
    if ((rel != null)) {
      const objs = new Set<any>([...new Set<any>(rel.RelatedObjects), ...productsOccurrences]);
      rel.RelatedObjects = Array.from<any>(objs);
    } else {
      rel = file.create("IfcRelDefinesByProperties", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": Array.from<any>(productsOccurrences), "RelatingPropertyDefinition": pset }) });
    }
  }
  for (product of productsTypes) {
    const psets = Array.from<any>((product.HasPropertySets ?? []));
    product.HasPropertySets = [...psets, ...[pset]];
  }
  return rel;
}
