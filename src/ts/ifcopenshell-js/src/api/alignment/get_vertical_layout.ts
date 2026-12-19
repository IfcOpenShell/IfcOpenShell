// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_vertical_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getVerticalLayout(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const rel of alignment.IsNestedBy) {
    for (const layout of rel.RelatedObjects) {
      if (layout.isA("IfcAlignmentVertical")) {
        return layout;
      }
    }
  }
  return null;
}
