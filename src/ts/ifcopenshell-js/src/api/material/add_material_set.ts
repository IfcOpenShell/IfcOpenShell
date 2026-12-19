// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/add_material_set.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type MATERIAL_SET_TYPE = "IfcMaterialLayerSet" | "IfcMaterialProfileSet" | "IfcMaterialConstituentSet" | "IfcMaterialList";

export function addMaterialSet(file: ifcopenshell.File, options: { name?: string; setType?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", setType = "IfcMaterialConstituentSet", } = options;
  if ((setType === "IfcMaterialLayerSet")) {
    return file.create("IfcMaterialLayerSet", { LayerSetName: (name || "Unnamed") });
  } else if ((setType === "IfcMaterialList")) {
    return file.create("IfcMaterialList");
  }
  return file.create(setType, { Name: (name || "Unnamed") });
}
