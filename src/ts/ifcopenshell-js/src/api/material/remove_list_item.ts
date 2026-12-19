// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/remove_list_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeListItem(file: ifcopenshell.File, materialList: ifcopenshell.EntityInstance, options: { materialIndex?: number; } = {}): void {
  let { materialIndex = 0, } = options;
  const materials = Array.from<any>(materialList.Materials);
  materials.splice(materialIndex, 1)[0];
  materialList.Materials = materials;
}
