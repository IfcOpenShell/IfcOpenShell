// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_alignment_segment_nest.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getAlignmentSegmentNest(layout: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const nest of layout.IsNestedBy) {
    for (const relatedObject of nest.RelatedObjects) {
      if (relatedObject.isA("IfcAlignmentSegment")) {
        return nest;
      }
    }
  }
  return null;
}
