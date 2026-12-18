// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_load_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addStructuralLoadGroup(file: ifcopenshell.File, options: { name?: string; actionType?: string; actionSource?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", actionType = "NOTDEFINED", actionSource = "NOTDEFINED", } = options;
  const loadGroup = api_root_create_entity.createEntity(file, { ifcClass: "IfcStructuralLoadGroup", predefinedType: "LOAD_GROUP", name });
  loadGroup.ActionType = actionType;
  loadGroup.ActionSource = actionSource;
  return loadGroup;
}
