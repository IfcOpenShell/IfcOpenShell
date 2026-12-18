// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/unassign_product.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignProduct(file: ifcopenshell.File, relatingProduct: ifcopenshell.EntityInstance, relatedObject: ifcopenshell.EntityInstance): void {
  for (const rel of (relatedObject.HasAssignments ?? [])) {
    if ((!(rel.isA("IfcRelAssignsToProduct")) || (rel.RelatingProduct !== relatingProduct))) {
      continue;
    }
    const relatedObjects = rel.RelatedObjects.filter((o: any) => (o !== relatedObject));
    if (relatedObjects.length > 0) {
      rel.RelatedObjects = relatedObjects;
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
