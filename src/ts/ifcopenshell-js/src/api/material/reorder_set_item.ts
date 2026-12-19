// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/reorder_set_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function reorderSetItem(file: ifcopenshell.File, materialSet: ifcopenshell.EntityInstance, options: { oldIndex?: number; newIndex?: number; } = {}): void {
  let { oldIndex = 0, newIndex = 0, } = options;
  let setName: any;
  if (materialSet.isA("IfcMaterialConstituentSet")) {
    setName = "MaterialConstituents";
  } else if (materialSet.isA("IfcMaterialLayerSet")) {
    setName = "MaterialLayers";
  } else if (materialSet.isA("IfcMaterialProfileSet")) {
    setName = "MaterialProfiles";
  } else if (materialSet.isA("IfcMaterialList")) {
    setName = "Materials";
  } else {
    throw new Error(`Unexpected material set type: '${materialSet.isA()}'.`);
  }
  const items = Array.from<any>((materialSet[setName] ?? []));
  items.splice(newIndex, 0, items.splice(oldIndex, 1)[0]);
  (materialSet[setName] = items);
}
