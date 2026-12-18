// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/remove_constraint.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeConstraint(file: ifcopenshell.File, constraint: ifcopenshell.EntityInstance): void {
  file.remove(constraint);
  for (const rel of file.byType("IfcRelAssociatesConstraint")) {
    if (!(rel.RelatingConstraint)) {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
}
