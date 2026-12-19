// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset_template/edit_pset_template.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editPsetTemplate(file: ifcopenshell.File, psetTemplate: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (psetTemplate[name] = value);
  }
}
