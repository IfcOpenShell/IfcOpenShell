// Transpiled from src/ifcopenshell-python/ifcopenshell/api/group/unassign_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignGroup(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, group: ifcopenshell.EntityInstance): void {
  if (!(group.IsGroupedBy.length > 0)) {
    return null;
  }
  const rel = group.IsGroupedBy[0];
  let relatedObjects = ((t: any) => ((t?.size ?? 0) > 0) ? t : new Set<any>())(new Set<any>(rel.RelatedObjects));
  const productsSet = new Set<any>(products);
  Array.from<any>(productsSet).forEach((v: any) => relatedObjects.delete(v));
  if ((relatedObjects?.size ?? 0) > 0) {
    rel.RelatedObjects = Array.from<any>(relatedObjects);
    api_owner_update_owner_history.updateOwnerHistory(file, rel);
  } else {
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
}
