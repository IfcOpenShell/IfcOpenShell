// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/remove_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeProfile(file: ifcopenshell.File, profile: ifcopenshell.EntityInstance, options: { shouldRemoveProfileDef?: boolean; shouldRemoveMaterial?: boolean; } = {}): void {
  let { shouldRemoveProfileDef = false, shouldRemoveMaterial = false, } = options;
  const subelements = new Set<any>();
  for (const attribute of profile.entries().map(([, v]) => v)) {
    if ((attribute instanceof ifcopenshell.EntityInstance)) {
      subelements.add(attribute);
    }
  }
  file.remove(profile);
  for (const subelement of subelements) {
    if ((subelement.isA("IfcMaterial") && !(shouldRemoveMaterial))) {
      continue;
    } else if ((subelement.isA("IfcProfileDef") && !(shouldRemoveProfileDef))) {
      continue;
    }
    util_element.removeDeep2(file, subelement);
  }
}
