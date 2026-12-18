// Transpiled from src/ifcopenshell-python/ifcopenshell/api/group/remove_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_remove_pset from "../../api/pset/remove_pset.js";
import * as util_element from "../../util/element.js";

export function removeGroup(file: ifcopenshell.File, group: ifcopenshell.EntityInstance): void {
  let history: any, inverse: any;
  for (const inverseId of Array.from<any>(file.getInverse(group)).map((i: any) => (i.id()))) {
    try {
      inverse = file.byId(inverseId);
    } catch (error) {
      continue;
    }
    if (inverse.isA("IfcRelDefinesByProperties")) {
      api_pset_remove_pset.removePset(file, group, inverse.RelatingPropertyDefinition);
    } else if (inverse.isA("IfcRelAssignsToGroup")) {
      if ((inverse.RelatingGroup === group)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          util_element.removeDeep2(file, history);
        }
      } else if ((inverse.RelatedObjects.length === 1)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          util_element.removeDeep2(file, history);
        }
      }
    }
  }
  history = group.OwnerHistory;
  file.remove(group);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
