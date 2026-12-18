// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/edit_application.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editApplication(file: ifcopenshell.File, application: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (application[name] = value);
  }
}
