// Transpiled from src/ifcopenshell-python/ifcopenshell/api/drawing/edit_text_literal.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editTextLiteral(file: ifcopenshell.File, textLiteral: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (textLiteral[name] = value);
  }
}
