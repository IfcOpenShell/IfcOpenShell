// Transpiled from src/ifcopenshell-python/ifcopenshell/api/control/unassign_control.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { updateOwnerHistory } from "../../api/owner/update_owner_history.js";
import { removeDeep2 } from "../../util/element.js";

export function unassignControl(file: ifcopenshell.File, relatingControl: ifcopenshell.EntityInstance, relatedObjects: Array<ifcopenshell.EntityInstance>): void {
  let rel: any;
  const relatedObjectsSet = new Set<any>(relatedObjects);
  const controlAssignments = new Set<any>(relatingControl.Controls);
  const rels = new Set<any>(Array.from<any>(relatedObjectsSet).flatMap((obj: any) => Array.from<any>(obj.HasAssignments).filter((rel: any) => controlAssignments.has(rel)).map((rel: any) => (rel))));
  for (rel of rels) {
    const relatedObjectsNew = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(relatedObjectsSet));
    if ((relatedObjectsNew?.size ?? 0) > 0) {
      rel.RelatedObjects = Array.from<any>(relatedObjectsNew);
      updateOwnerHistory(file, rel);
    } else {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        removeDeep2(file, history);
      }
    }
  }
}
