// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_boundary_condition.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeStructuralBoundaryCondition(file: ifcopenshell.File, options: { connection?: ifcopenshell.EntityInstance | null; boundaryCondition?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { connection = null, boundaryCondition = null, } = options;
  if (connection) {
    if (!(connection.AppliedCondition)) {
      return null;
    }
    const appliedCondition = connection.AppliedCondition;
    if ((file.getTotalInverses(appliedCondition) === 1)) {
      file.remove(appliedCondition);
    }
    connection.AppliedCondition = null;
  } else {
    if (!(boundaryCondition)) throw new Error("Either connection or boundary_condition must be provided.");
    for (const conn of file.getInverse(boundaryCondition)) {
      conn.AppliedCondition = null;
    }
    file.remove(boundaryCondition);
  }
}
