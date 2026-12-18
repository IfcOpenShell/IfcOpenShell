// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_horizontal_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getHorizontalLayout(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const rel of alignment.IsNestedBy) {
    for (const layout of rel.RelatedObjects) {
      if (layout.isA("IfcAlignmentHorizontal")) {
        return layout;
      }
    }
  }
  return null;
}
