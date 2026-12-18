// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_load_combination.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addStructuralLoadCombination(file: ifcopenshell.File, options: { name?: string; purpose?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", purpose = null, } = options;
  const loadCombination = api_root_create_entity.createEntity(file, { ifcClass: "IfcStructuralLoadGroup", predefinedType: "LOAD_COMBINATION", name });
  loadCombination.ActionType = "NOTDEFINED";
  loadCombination.ActionSource = "NOTDEFINED";
  loadCombination.Purpose = purpose;
  return loadCombination;
}
