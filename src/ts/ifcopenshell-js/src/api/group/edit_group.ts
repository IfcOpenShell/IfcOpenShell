// Transpiled from src/ifcopenshell-python/ifcopenshell/api/group/edit_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editGroup(file: ifcopenshell.File, group: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (group[name] = value);
  }
}
