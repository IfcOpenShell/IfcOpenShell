// Transpiled from src/ifcopenshell-python/ifcopenshell/api/type/unassign_type.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignType(file: ifcopenshell.File, relatedObjects: Array<ifcopenshell.EntityInstance>): void {
  let rel: any, rels: any;
  let relatedObjectsSet = new Set<any>(relatedObjects);
  if ((file.schema() === "IFC2X3")) {
    rels = new Set<any>(Array.from<any>(relatedObjectsSet).filter((object: any) => (rel = (Array.from<any>(object.IsDefinedBy).filter((rel: any) => rel.isA("IfcRelDefinesByType"))[0] ?? null))).map((object: any) => (rel)));
  } else {
    rels = new Set<any>(Array.from<any>(relatedObjectsSet).filter((object: any) => (rel = (Array.from<any>(object.IsTypedBy)[0] ?? null))).map((object: any) => (rel)));
  }
  for (rel of rels) {
    relatedObjectsSet = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(relatedObjectsSet));
    if ((relatedObjectsSet?.size ?? 0) > 0) {
      rel.RelatedObjects = Array.from<any>(relatedObjectsSet);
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
