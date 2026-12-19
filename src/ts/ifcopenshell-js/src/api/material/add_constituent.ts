// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/add_constituent.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addConstituent(file: ifcopenshell.File, constituentSet: ifcopenshell.EntityInstance, material: ifcopenshell.EntityInstance, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, } = options;
  const constituents = Array.from<any>((constituentSet.MaterialConstituents ?? []));
  const constituent = file.create("IfcMaterialConstituent", { Material: material, Name: name });
  constituents.push(constituent);
  constituentSet.MaterialConstituents = constituents;
  return constituent;
}
