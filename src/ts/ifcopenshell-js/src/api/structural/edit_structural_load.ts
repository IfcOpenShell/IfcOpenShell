// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_load.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editStructuralLoad(file: ifcopenshell.File, structuralLoad: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (structuralLoad[name] = value);
  }
}
