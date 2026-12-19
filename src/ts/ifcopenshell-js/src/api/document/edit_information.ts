// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/edit_information.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editInformation(file: ifcopenshell.File, information: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (information[name] = value);
  }
}
