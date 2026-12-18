// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_layer_usage.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editLayerUsage(file: ifcopenshell.File, usage: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (usage[name] = value);
  }
}
