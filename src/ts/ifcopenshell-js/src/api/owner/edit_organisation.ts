// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/edit_organisation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editOrganisation(file: ifcopenshell.File, organisation: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (organisation[name] = value);
  }
}
