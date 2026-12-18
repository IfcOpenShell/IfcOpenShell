// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/remove_constituent.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeConstituent(file: ifcopenshell.File, constituent: ifcopenshell.EntityInstance, options: { shouldRemoveMaterial?: boolean; } = {}): void {
  let { shouldRemoveMaterial = false, } = options;
  const material = constituent.Material;
  file.remove(constituent);
  if ((material && shouldRemoveMaterial)) {
    util_element.removeDeep2(file, material);
  }
}
