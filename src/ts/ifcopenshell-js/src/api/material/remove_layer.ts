// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/remove_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeLayer(file: ifcopenshell.File, layer: ifcopenshell.EntityInstance, options: { shouldRemoveMaterial?: boolean; } = {}): void {
  let { shouldRemoveMaterial = false, } = options;
  const material = layer.Material;
  file.remove(layer);
  if ((material && shouldRemoveMaterial)) {
    util_element.removeDeep2(file, material);
  }
}
