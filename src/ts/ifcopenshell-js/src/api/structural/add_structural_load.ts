// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_load.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addStructuralLoad(file: ifcopenshell.File, options: { name?: string; ifcClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, ifcClass = "IfcStructuralLoadLinearForce", } = options;
  return file.create(ifcClass, { Name: name });
}
