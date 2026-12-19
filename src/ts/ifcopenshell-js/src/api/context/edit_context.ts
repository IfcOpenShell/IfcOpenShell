// Transpiled from src/ifcopenshell-python/ifcopenshell/api/context/edit_context.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editContext(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (context[name] = value);
  }
}
