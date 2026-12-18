// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_load_case.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addStructuralLoadCase(file: ifcopenshell.File, options: { name?: string; actionType?: string; actionSource?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", actionType = "NOTDEFINED", actionSource = "NOTDEFINED", } = options;
  const ifcClass = ((file.schema() === "IFC2X3") ? "IfcStructuralLoadGroup" : "IfcStructuralLoadCase");
  const loadCase = api_root_create_entity.createEntity(file, { ifcClass, predefinedType: "LOAD_CASE", name });
  loadCase.ActionType = actionType;
  loadCase.ActionSource = actionSource;
  return loadCase;
}
