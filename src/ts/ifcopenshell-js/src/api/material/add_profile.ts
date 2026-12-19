// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/add_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addProfile(file: ifcopenshell.File, profileSet: ifcopenshell.EntityInstance, options: { material?: ifcopenshell.EntityInstance | null; profile?: ifcopenshell.EntityInstance | null; name?: string; } = {}): ifcopenshell.EntityInstance {
  let { material = null, profile = null, name = null, } = options;
  const profiles = Array.from<any>((profileSet.MaterialProfiles ?? []));
  const matProfile = file.create("IfcMaterialProfile", { Name: name });
  if (material) {
    matProfile.Material = material;
  }
  if (profile) {
    matProfile.Profile = profile;
  }
  profiles.push(matProfile);
  profileSet.MaterialProfiles = profiles;
  return matProfile;
}
