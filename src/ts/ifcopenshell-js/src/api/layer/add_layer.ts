// Transpiled from src/ifcopenshell-python/ifcopenshell/api/layer/add_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addLayer(file: ifcopenshell.File, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", } = options;
  return file.create("IfcPresentationLayerAssignment", { Name: name });
}
