// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/add_parameterized_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type ProfileType = "AREA" | "CURVE";

export function addParameterizedProfile(file: ifcopenshell.File, ifcClass: string, options: { profileType?: string; } = {}): ifcopenshell.EntityInstance {
  let { profileType = "AREA", } = options;
  return file.create(ifcClass, { ProfileType: profileType });
}
