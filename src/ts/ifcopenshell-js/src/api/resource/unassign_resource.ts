// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/unassign_resource.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { updateOwnerHistory } from "../../api/owner/update_owner_history.js";
import { removeDeep2 } from "../../util/element.js";

export function unassignResource(file: ifcopenshell.File, relatingResource: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): void {
  for (const rel of (relatedObject.HasAssignments ?? [])) {
    if ((!(rel.isA("IfcRelAssignsToResource")) || (rel.RelatingResource !== relatingResource))) {
      continue;
    }
    if ((rel.RelatedObjects.length === 1)) {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        removeDeep2(file, history);
      }
      return null;
    }
    const relatedObjects = Array.from<any>(rel.RelatedObjects);
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(relatedObject));
    rel.RelatedObjects = relatedObjects;
    updateOwnerHistory(file, rel);
  }
}
