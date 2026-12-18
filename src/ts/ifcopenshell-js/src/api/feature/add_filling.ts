// Transpiled from src/ifcopenshell-python/ifcopenshell/api/feature/add_filling.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function addFilling(file: ifcopenshell.File, opening: ifcopenshell.EntityInstance, element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const fillsVoids = element.FillsVoids;
  if (fillsVoids.length > 0) {
    if ((fillsVoids[0].RelatingOpeningElement === opening)) {
      return fillsVoids[0];
    }
    const history = fillsVoids[0].OwnerHistory;
    file.remove(fillsVoids[0]);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  return file.create("IfcRelFillsElement", { GlobalId: ifcopenshell.guid.new(), RelatingOpeningElement: opening, RelatedBuildingElement: element });
}
