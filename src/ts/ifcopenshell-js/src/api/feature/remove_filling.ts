// Transpiled from src/ifcopenshell-python/ifcopenshell/api/feature/remove_filling.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeDeep2 } from "../../util/element.js";

export function removeFilling(file: ifcopenshell.File, element: ifcopenshell.EntityInstance): void {
  for (const rel of file.byType("IfcRelFillsElement")) {
    if ((rel.RelatedBuildingElement === element)) {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        removeDeep2(file, history);
      }
      break;
    }
  }
}
