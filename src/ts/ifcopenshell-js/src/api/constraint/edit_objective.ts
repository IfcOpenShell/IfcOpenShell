// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/edit_objective.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editObjective(file: ifcopenshell.File, objective: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (objective[name] = value);
  }
}
