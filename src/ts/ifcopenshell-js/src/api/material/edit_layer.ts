// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editLayer(file: ifcopenshell.File, layer: ifcopenshell.EntityInstance, options: { attributes?: { [key: string]: any } | null; material?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { attributes = null, material = null, } = options;
  for (const [name, value] of Object.entries<any>(((Object.keys(attributes ?? {}).length > 0) ? attributes : ({  })))) {
    (layer[name] = value);
  }
  if (material) {
    layer.Material = material;
  }
}
