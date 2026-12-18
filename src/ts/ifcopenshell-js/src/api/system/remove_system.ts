// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/remove_system.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_remove_pset from "../../api/pset/remove_pset.js";
import * as util_element from "../../util/element.js";

export function removeSystem(file: ifcopenshell.File, system: ifcopenshell.EntityInstance): void {
  let history: any, inverse: any;
  for (const inverseId of Array.from<any>(file.getInverse(system)).map((i: any) => (i.id()))) {
    try {
      inverse = file.byId(inverseId);
    } catch (error) {
      continue;
    }
    if (inverse.isA("IfcRelDefinesByProperties")) {
      api_pset_remove_pset.removePset(file, system, inverse.RelatingPropertyDefinition);
    } else if (inverse.isA("IfcRelAssignsToGroup")) {
      if ((inverse.RelatingGroup === system)) {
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
  history = system.OwnerHistory;
  file.remove(system);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
