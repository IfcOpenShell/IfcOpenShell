// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/edit_person.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editPerson(file: ifcopenshell.File, person: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (person[name] = value);
  }
}
