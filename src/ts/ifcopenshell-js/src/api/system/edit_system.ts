// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/edit_system.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editSystem(file: ifcopenshell.File, system: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (system[name] = value);
  }
}
