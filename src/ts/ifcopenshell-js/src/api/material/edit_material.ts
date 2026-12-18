// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editMaterial(file: ifcopenshell.File, material: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (material[name] = value);
  }
}
