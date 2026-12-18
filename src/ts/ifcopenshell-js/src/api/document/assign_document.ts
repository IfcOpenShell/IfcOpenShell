// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/assign_document.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function assignDocument(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, document: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let productsSet: any, rel: any;
  const referencedElements = util_element.getReferencedElements(document);
  productsSet = new Set<any>(products);
  productsSet = ((other: Set<any>) => new Set<any>([...productsSet].filter((v: any) => !other.has(v))))(new Set<any>(referencedElements));
  if (!((productsSet?.size ?? 0) > 0)) {
    return null;
  }
  if ((file.schema() === "IFC2X3")) {
    rel = (Array.from<any>(file.byType("IfcRelAssociatesDocument")).filter((r: any) => (r.RelatingDocument === document))[0] ?? null);
  } else {
    const ifcClass = document.isA();
    if ((ifcClass === "IfcDocumentReference")) {
      rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(document.DocumentRefForObjects[Symbol.iterator]().next());
    } else if ((ifcClass === "IfcDocumentInformation")) {
      rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(document.DocumentInfoForObjects[Symbol.iterator]().next());
    } else {
      if (!(false)) throw new Error(`Unexpected document type: ${ifcClass}`);
    }
  }
  if (!(rel)) {
    return file.create("IfcRelAssociatesDocument", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatedObjects: Array.from<any>(productsSet), RelatingDocument: document });
  }
  const relatedObjects = new Set<any>([...new Set<any>(rel.RelatedObjects), ...productsSet]);
  rel.RelatedObjects = Array.from<any>(relatedObjects);
  api_owner_update_owner_history.updateOwnerHistory(file, rel);
  return rel;
}
