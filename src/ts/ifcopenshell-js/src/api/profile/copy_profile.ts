// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/copy_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { copy, copyDeep } from "../../util/element.js";

export function copyProfile(file: ifcopenshell.File, profile: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const newProfile = copyDeep(file, profile);
  const inverses = file.getInverse(profile);
  const psets = Array.from<any>(inverses).filter((i: any) => i.isA("IfcProfileProperties"));
  for (const pset of psets) {
    const newPset = copy(file, pset);
    newPset.ProfileDefinition = newProfile;
  }
  return newProfile;
}
