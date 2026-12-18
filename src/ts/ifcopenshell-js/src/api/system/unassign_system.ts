// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/unassign_system.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignGroup } from "../../api/group/unassign_group.js";

export function unassignSystem(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, system: ifcopenshell.EntityInstance): void {
  unassignGroup(file, products, system);
}
