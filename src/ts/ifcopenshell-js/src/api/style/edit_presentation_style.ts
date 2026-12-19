// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/edit_presentation_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editPresentationStyle(file: ifcopenshell.File, style: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (style[name] = value);
  }
}
