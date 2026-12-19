// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_assigned_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editAssignedMaterial(file: ifcopenshell.File, element: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (element[name] = value);
  }
}
