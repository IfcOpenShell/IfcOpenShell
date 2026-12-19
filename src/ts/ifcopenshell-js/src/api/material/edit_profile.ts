// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editProfile(file: ifcopenshell.File, profile: ifcopenshell.EntityInstance, options: { attributes?: { [key: string]: any } | null; profileDef?: ifcopenshell.EntityInstance | null; material?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { attributes = null, profileDef = null, material = null, } = options;
  for (const [name, value] of Object.entries<any>(((Object.keys(attributes ?? {}).length > 0) ? attributes : ({  })))) {
    (profile[name] = value);
  }
  if (material) {
    profile.Material = material;
  }
  if (profileDef) {
    profile.Profile = profileDef;
  }
}
