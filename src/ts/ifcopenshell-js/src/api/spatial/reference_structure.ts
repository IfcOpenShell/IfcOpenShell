// Transpiled from src/ifcopenshell-python/ifcopenshell/api/spatial/reference_structure.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function referenceStructure(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, relatingStructure: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let rel: any;
  const structure = relatingStructure;
  const productsSet = new Set<any>(products);
  if (!((productsSet?.size ?? 0) > 0)) {
    return null;
  }
  const referenced = util_element.getStructureReferencedElements(structure);
  const productsToAssign = ((other: Set<any>) => new Set<any>([...productsSet].filter((v: any) => !other.has(v))))(new Set<any>(referenced));
  rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(structure.ReferencesElements[Symbol.iterator]().next());
  if (!((productsToAssign?.size ?? 0) > 0)) {
    return rel;
  }
  if ((rel == null)) {
    rel = file.create("IfcRelReferencedInSpatialStructure", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatedElements: Array.from<any>(productsToAssign), RelatingStructure: structure });
  } else {
    const relatedElements = new Set<any>([...new Set<any>(rel.RelatedElements), ...productsToAssign]);
    rel.RelatedElements = Array.from<any>(relatedElements);
    api_owner_update_owner_history.updateOwnerHistory(file, rel);
  }
  return rel;
}
