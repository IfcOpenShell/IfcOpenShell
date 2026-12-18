// Transpiled from src/ifcopenshell-python/ifcopenshell/api/group/add_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";

export function addGroup(file: ifcopenshell.File, options: { name?: string; description?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", description = null, } = options;
  return file.create("IfcGroup", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), Name: name, Description: description });
}
