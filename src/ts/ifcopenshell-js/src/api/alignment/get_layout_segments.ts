// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_layout_segments.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getLayoutSegments(layout: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const segments = [];
  for (const rel of layout.IsNestedBy) {
    for (const segment of rel.RelatedObjects) {
      if (segment.isA("IfcAlignmentSegment")) {
        segments.push(segment);
      }
    }
  }
  return segments;
}
