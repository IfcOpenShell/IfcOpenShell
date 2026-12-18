// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_connection_condition.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeStructuralConnectionCondition(file: ifcopenshell.File, relation: ifcopenshell.EntityInstance): void {
  let condition: any;
  if (((condition = relation.AppliedCondition) && (file.getTotalInverses(condition) === 1))) {
    file.remove(condition);
  }
  const history = relation.OwnerHistory;
  file.remove(relation);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
