// Transpiled from src/ifcopenshell-python/ifcopenshell/api/layer/remove_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeLayer(file: ifcopenshell.File, layer: ifcopenshell.EntityInstance): void {
  file.remove(layer);
}
