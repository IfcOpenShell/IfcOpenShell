// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_curve_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getAlignmentSegmentNest } from "../../api/alignment/get_alignment_segment_nest.js";
import { getLayoutCurve } from "../../api/alignment/get_layout_curve.js";
import { _getCurveSegmentCount } from "../../api/alignment/get_mapped_segments.js";

export function getCurveSegment(layout: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let index = 0;
  const segmentNest = getAlignmentSegmentNest(layout);
  for (const relatedObject of segmentNest.RelatedObjects) {
    if ((relatedObject === segment)) {
      break;
    }
    const n = _getCurveSegmentCount(relatedObject);
    index += n;
  }
  const curve = getLayoutCurve(layout);
  if ((curve && (index < curve.Segments.length))) {
    return curve.Segments[index];
  } else {
    return null;
  }
  return null;
}
