// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_load_case.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editStructuralLoadCase(file: ifcopenshell.File, loadCase: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (loadCase[name] = value);
  }
}
