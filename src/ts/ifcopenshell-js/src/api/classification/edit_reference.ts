// Transpiled from src/ifcopenshell-python/ifcopenshell/api/classification/edit_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editReference(file: ifcopenshell.File, reference: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (reference[name] = value);
  }
}
