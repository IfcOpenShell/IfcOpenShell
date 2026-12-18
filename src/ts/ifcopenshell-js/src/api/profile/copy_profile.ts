// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/copy_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function copyProfile(file: ifcopenshell.File, profile: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const newProfile = util_element.copyDeep(file, profile);
  const inverses = file.getInverse(profile);
  const psets = Array.from<any>(inverses).filter((i: any) => i.isA("IfcProfileProperties"));
  for (const pset of psets) {
    const newPset = util_element.copy(file, pset);
    newPset.ProfileDefinition = newProfile;
  }
  return newProfile;
}
