// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_add_zero_length_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_add_zero_length_segment from "../../api/alignment/add_zero_length_segment.js";
import * as api_alignment_get_layout_curve from "../../api/alignment/get_layout_curve.js";

export function _addZeroLengthSegment(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance): void {
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected layout type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  api_alignment_add_zero_length_segment.addZeroLengthSegment(file, layout);
  const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
  if (curve) {
    api_alignment_add_zero_length_segment.addZeroLengthSegment(file, curve);
  }
}
