// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_layout_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_alignment from "../../api/alignment/get_alignment.js";
import * as api_alignment_get_curve from "../../api/alignment/get_curve.js";

export function getLayoutCurve(layout: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const alignment = api_alignment_get_alignment.getAlignment(layout);
  let curve = api_alignment_get_curve.getCurve(alignment);
  if (curve) {
    if (layout.isA("IfcAlignmentHorizontal")) {
      if (curve.isA("IfcGradientCurve")) {
        curve = curve.BaseCurve;
      } else if (curve.isA("IfcSegmentedReferenceCurve")) {
        curve = curve.BaseCurve.BaseCurve;
      }
    } else if (layout.isA("IfcAlignmentVertical")) {
      if (curve.isA("IfcSegmentedReferenceCurve")) {
        curve = curve.BaseCurve;
      }
    }
  }
  return curve;
}
