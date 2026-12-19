// Transpiled from src/ifcopenshell-python/ifcopenshell/api/layer/edit_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editLayer(file: ifcopenshell.File, layer: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (layer[name] = value);
  }
}
