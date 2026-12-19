// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/edit_resource.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editResource(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (resource[name] = value);
  }
}
