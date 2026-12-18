// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/edit_role.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editRole(file: ifcopenshell.File, role: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (role[name] = value);
  }
}
