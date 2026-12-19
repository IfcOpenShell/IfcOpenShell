// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/edit_address.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editAddress(file: ifcopenshell.File, address: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (address[name] = value);
  }
}
