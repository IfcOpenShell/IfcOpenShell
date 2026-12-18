// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_curve_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_alignment_segment_nest from "../../api/alignment/get_alignment_segment_nest.js";
import * as api_alignment_get_layout_curve from "../../api/alignment/get_layout_curve.js";
import * as api_alignment_get_mapped_segments from "../../api/alignment/get_mapped_segments.js";

export function getCurveSegment(layout: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let index = 0;
  const segmentNest = api_alignment_get_alignment_segment_nest.getAlignmentSegmentNest(layout);
  for (const relatedObject of segmentNest.RelatedObjects) {
    if ((relatedObject === segment)) {
      break;
    }
    const n = api_alignment_get_mapped_segments._getCurveSegmentCount(relatedObject);
    index += n;
  }
  const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
  if ((curve && (index < curve.Segments.length))) {
    return curve.Segments[index];
  } else {
    return null;
  }
  return null;
}
