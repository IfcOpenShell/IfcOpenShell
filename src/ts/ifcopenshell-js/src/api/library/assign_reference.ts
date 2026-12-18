// Transpiled from src/ifcopenshell-python/ifcopenshell/api/library/assign_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function assignReference(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, reference: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let productsSet: any, rel: any;
  const referencedElements = util_element.getReferencedElements(reference);
  productsSet = new Set<any>(products);
  productsSet = ((other: Set<any>) => new Set<any>([...productsSet].filter((v: any) => !other.has(v))))(new Set<any>(referencedElements));
  if (!((productsSet?.size ?? 0) > 0)) {
    return null;
  }
  if ((file.schema() === "IFC2X3")) {
    rel = (Array.from<any>(file.byType("IfcRelAssociatesLibrary")).filter((r: any) => (r.RelatingLibrary === reference))[0] ?? null);
  } else {
    rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(reference.LibraryRefForObjects[Symbol.iterator]().next());
  }
  if (!(rel)) {
    return file.create("IfcRelAssociatesLibrary", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatedObjects: Array.from<any>(productsSet), RelatingLibrary: reference });
  }
  const relatedObjects = new Set<any>([...new Set<any>(rel.RelatedObjects), ...productsSet]);
  rel.RelatedObjects = Array.from<any>(relatedObjects);
  api_owner_update_owner_history.updateOwnerHistory(file, rel);
  return rel;
}
