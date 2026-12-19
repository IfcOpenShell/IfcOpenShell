// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_alignment_layout_nest.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getAlignmentLayoutNest(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const layoutTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  for (const nest of alignment.IsNestedBy) {
    for (const relatedObject of nest.RelatedObjects) {
      if (layoutTypes.includes(relatedObject.isA())) {
        return nest;
      }
    }
  }
  return null;
}
