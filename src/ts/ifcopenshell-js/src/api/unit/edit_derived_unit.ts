// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/edit_derived_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editDerivedUnit(file: ifcopenshell.File, unit: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (unit[name] = value);
  }
}
