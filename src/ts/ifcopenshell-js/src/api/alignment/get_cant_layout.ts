// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_cant_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getCantLayout(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const rel of alignment.IsNestedBy) {
    for (const layout of rel.RelatedObjects) {
      if (layout.isA("IfcAlignmentCant")) {
        return layout;
      }
    }
  }
  return null;
}
