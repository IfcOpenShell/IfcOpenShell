// Transpiled from src/ifcopenshell-python/ifcopenshell/api/classification/edit_classification.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editClassification(file: ifcopenshell.File, classification: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (classification[name] = value);
  }
}
