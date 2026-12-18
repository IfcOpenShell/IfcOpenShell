// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/add_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addMaterial(file: ifcopenshell.File, options: { name?: string; category?: string; description?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, category = null, description = null, } = options;
  const material = file.create("IfcMaterial", { ...({ "Name": (name || "Unnamed") }) });
  if (category) {
    material.Category = category;
  }
  if (description) {
    material.Description = description;
  }
  return material;
}
