// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_mapped_segments.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_layout_curve from "../../api/alignment/get_layout_curve.js";

export function _getCurveSegmentCount(segment: ifcopenshell.EntityInstance): number {
  if (segment.DesignParameters.isA("IfcAlignmentHorizontalSegment")) {
    return ((segment.DesignParameters.PredefinedType === "HELMERTCURVE") ? 2 : 1);
  } else if (segment.DesignParameters.isA("IfcAlignmentVerticalSegment")) {
    return 1;
  } else if (segment.DesignParameters.isA("IfcAlignmentCantSegment")) {
    return ((segment.DesignParameters.PredefinedType === "HELMERTCURVE") ? 2 : 1);
  }
  return null;
}

export function getMappedSegments(layoutSegment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const expectedType = "IfcAlignmentSegment";
  if (!(layoutSegment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${layoutSegment.isA()}'.`);
  }
  const layout = layoutSegment.Nests[0].RelatingObject;
  const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
  let index = 0;
  for (const seg of layout.IsNestedBy[0].RelatedObjects) {
    index += _getCurveSegmentCount(seg);
    if ((seg === layoutSegment)) {
      break;
    }
  }
  const segmentCount = _getCurveSegmentCount(layoutSegment);
  if ((segmentCount === 1)) {
    return [curve.Segments[(index - segmentCount)], null];
  } else {
    return [curve.Segments[(index - segmentCount)], curve.Segments[index]];
  }
  return null;
}
