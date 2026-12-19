// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/add_list_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addListItem(file: ifcopenshell.File, materialList: ifcopenshell.EntityInstance, material: ifcopenshell.EntityInstance): void {
  const materials = Array.from<any>((materialList.Materials ?? []));
  materials.push(material);
  materialList.Materials = materials;
}
