// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/remove_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removePset } from "../../api/pset/remove_pset.js";
import { removeDeep2 } from "../../util/element.js";

export function removeProfile(file: ifcopenshell.File, profile: ifcopenshell.EntityInstance): void {
  let pset: any;
  const isIfc2x3 = (file.schema() === "IFC2X3");
  const subelements = new Set<any>();
  for (const attribute of profile.entries().map(([, v]) => v)) {
    if ((attribute instanceof ifcopenshell.EntityInstance)) {
      subelements.add(attribute);
    }
  }
  let profilePsets = [];
  if (isIfc2x3) {
    for (pset of file.byType("IfcProfileProperties")) {
      if ((pset.ProfileDefinition !== profile)) {
        continue;
      }
      profilePsets.push(pset);
    }
  } else {
    profilePsets = profile.HasProperties;
  }
  for (pset of profilePsets) {
    removePset(file, profile, pset);
  }
  file.remove(profile);
  for (const subelement of subelements) {
    removeDeep2(file, subelement);
  }
}
