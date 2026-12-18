// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_alignment_layouts.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getAlignmentLayouts(alignment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const layouts = [];
  for (const rel of alignment.IsNestedBy) {
    for (const layout of rel.RelatedObjects) {
      if ((layout.isA("IfcAlignmentHorizontal") || layout.isA("IfcAlignmentVertical") || layout.isA("IfcAlignmentCant"))) {
        layouts.push(layout);
      }
    }
  }
  return layouts;
}
