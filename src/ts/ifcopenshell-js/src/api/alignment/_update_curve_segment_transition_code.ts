// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_update_curve_segment_transition_code.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_curve_segment_transition_code from "../../api/alignment/get_curve_segment_transition_code.js";

export function _updateCurveSegmentTransitionCode(prevSegment: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): void {
  prevSegment.Transition = api_alignment_get_curve_segment_transition_code.getCurveSegmentTransitionCode(prevSegment, segment);
}
