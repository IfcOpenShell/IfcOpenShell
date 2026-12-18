// Transpiled from src/ifcopenshell-python/ifcopenshell/api/nest/change_nest.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function changeNest(file: ifcopenshell.File, item: ifcopenshell.EntityInstance, newParent: ifcopenshell.EntityInstance): void {
  if (!(item.Nests.length > 0)) {
    return null;
  }
  const nests = item.Nests[0];
  const relatedObjects = Array.from<any>(nests.RelatedObjects);
  ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(item));
  if (relatedObjects.length > 0) {
    nests.RelatedObjects = relatedObjects;
    api_owner_update_owner_history.updateOwnerHistory(file, nests);
  } else {
    const history = nests.OwnerHistory;
    file.remove(nests);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  api_nest_assign_object.assignObject(file, [item], newParent);
}
