// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/edit_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editProfile(file: ifcopenshell.File, profile: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (profile[name] = value);
  }
}
