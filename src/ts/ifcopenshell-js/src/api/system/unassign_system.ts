// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/unassign_system.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_group_unassign_group from "../../api/group/unassign_group.js";

export function unassignSystem(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, system: ifcopenshell.EntityInstance): void {
  api_group_unassign_group.unassignGroup(file, products, system);
}
