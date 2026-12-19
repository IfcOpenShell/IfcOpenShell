// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/has_zero_length_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function hasZeroLengthSegment(layout: ifcopenshell.EntityInstance): boolean {
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant", "IfcCompositeCurve", "IfcGradientCurve", "IfcSegmentedReferenceCurve"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received '${layout.isA()}`);
  }
  let result = false;
  if ((layout.isA("IfcCompositeCurve") || layout.isA("IfcGradientCurve") || layout.isA("IfcSegmentedReferenceCurve"))) {
    result = ((layout.Segments?.length > 0 && (0 < layout.Segments.length) && (layout.Segments.at(-1).SegmentLength.wrappedValue === 0.0)) ? true : false);
  } else {
    for (const rel of layout.IsNestedBy) {
      if ((0 < rel.RelatedObjects.length)) {
        const lastSegment = rel.RelatedObjects.at(-1);
        if (lastSegment.isA("IfcAlignmentSegment")) {
          if (lastSegment.DesignParameters.isA("IfcAlignmentHorizontalSegment")) {
            result = (lastSegment.DesignParameters.SegmentLength === 0.0);
          } else if (lastSegment.DesignParameters.isA("IfcAlignmentVerticalSegment")) {
            result = (lastSegment.DesignParameters.HorizontalLength === 0.0);
          } else if (lastSegment.DesignParameters.isA("IfcAlignmentCantSegment")) {
            result = (lastSegment.DesignParameters.HorizontalLength === 0.0);
          }
        }
      }
    }
  }
  return result;
}
