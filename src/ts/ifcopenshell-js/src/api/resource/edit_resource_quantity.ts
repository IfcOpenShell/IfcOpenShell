// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/edit_resource_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editResourceQuantity(file: ifcopenshell.File, physicalQuantity: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (physicalQuantity[name] = value);
  }
}
