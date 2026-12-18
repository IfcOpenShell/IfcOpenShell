// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_constituent.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editConstituent(file: ifcopenshell.File, constituent: ifcopenshell.EntityInstance, options: { attributes?: { [key: string]: any } | null; material?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { attributes = null, material = null, } = options;
  for (const [name, value] of Object.entries<any>(((Object.keys(attributes ?? {}).length > 0) ? attributes : ({  })))) {
    (constituent[name] = value);
  }
  constituent.Material = material;
}
