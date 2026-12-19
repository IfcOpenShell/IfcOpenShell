// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/name_segments.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function nameSegments(prefix: string, layout: ifcopenshell.EntityInstance): void {
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received '${layout.isA()}`);
  }
  let i = 1;
  for (const rel of layout.IsNestedBy) {
    for (const segment of rel.RelatedObjects) {
      if (segment.isA("IfcAlignmentSegment")) {
        segment.Name = `${prefix}${i}`;
        i += 1;
      }
    }
  }
}
