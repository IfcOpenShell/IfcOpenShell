// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/remove_material_set.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_material_unassign_material from "../../api/material/unassign_material.js";
import * as util_element from "../../util/element.js";

export function removeMaterialSet(file: ifcopenshell.File, material: ifcopenshell.EntityInstance): void {
  let setItems: any;
  const hasUsages = (material.isA("IfcMaterialLayerSet") || material.isA("IfcMaterialProfileSet"));
  if (hasUsages) {
    const elements = util_element.getElementsByMaterial(file, material);
    if ((elements?.size ?? 0) > 0) {
      api_material_unassign_material.unassignMaterial(file, Array.from<any>(elements));
    }
  }
  if (material.isA("IfcMaterialLayerSet")) {
    setItems = (material.MaterialLayers ?? []);
  } else if (material.isA("IfcMaterialProfileSet")) {
    setItems = (material.MaterialProfiles ?? []);
  } else if (material.isA("IfcMaterialConstituentSet")) {
    setItems = (material.MaterialConstituents ?? []);
  } else if (material.isA("IfcMaterialList")) {
    setItems = [];
  } else {
    throw new Error(`Unknown material set type: ${material.isA()}`);
  }
  for (const setItem of setItems) {
    file.remove(setItem);
  }
  const inverseElements = file.getInverse(material);
  file.remove(material);
  for (const inverse of inverseElements) {
    if (inverse.isA("IfcRelAssociatesMaterial")) {
      const history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcMaterialProperties")) {
      for (const prop of (inverse.Properties ?? [])) {
        file.remove(prop);
      }
      file.remove(inverse);
    }
  }
}
