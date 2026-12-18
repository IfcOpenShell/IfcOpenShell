// Transpiled from src/ifcopenshell-python/ifcopenshell/api/nest/unassign_object.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignObject(file: ifcopenshell.File, relatedObjects: Array<ifcopenshell.EntityInstance>): void {
  let rel: any, rels: any;
  const relatedObjectsSet = new Set<any>(relatedObjects);
  const ifc2x3 = (file.schema() === "IFC2X3");
  if (ifc2x3) {
    rels = new Set<any>(Array.from<any>(relatedObjectsSet).filter((object: any) => (rel = (Array.from<any>(object.Decomposes).filter((rel: any) => rel.isA("IfcRelNests"))[0] ?? null))).map((object: any) => (rel)));
  } else {
    rels = new Set<any>(Array.from<any>(relatedObjects).filter((object: any) => (rel = (Array.from<any>(object.Nests)[0] ?? null))).map((object: any) => (rel)));
  }
  for (rel of rels) {
    const curRelatedObjects = rel.RelatedObjects.filter((o: any) => !relatedObjectsSet.has(o));
    if (curRelatedObjects.length > 0) {
      rel.RelatedObjects = curRelatedObjects;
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
