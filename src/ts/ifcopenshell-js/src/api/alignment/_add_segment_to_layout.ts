// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_add_segment_to_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__add_segment_to_curve from "../../api/alignment/_add_segment_to_curve.js";
import * as api_alignment__get_segment_endpoint from "../../api/alignment/_get_segment_endpoint.js";
import * as api_alignment__update_zero_length_segment_placement from "../../api/alignment/_update_zero_length_segment_placement.js";
import * as api_alignment_get_alignment_segment_nest from "../../api/alignment/get_alignment_segment_nest.js";
import * as api_alignment_get_layout_curve from "../../api/alignment/get_layout_curve.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_nest_reorder_nesting from "../../api/nest/reorder_nesting.js";
import * as np from "numpy-ts";

export function _addSegmentToLayout(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, layoutSegment: ifcopenshell.EntityInstance): np.NDArray | null {
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  if (!(layoutSegment.isA("IfcAlignmentSegment"))) {
    throw new Error(`Expected to see IfcAlignmentSegment, instead received ${layoutSegment.isA()}.`);
  }
  api_nest_assign_object.assignObject(file, [layoutSegment], layout);
  api_nest_reorder_nesting.reorderNesting(file, layoutSegment, { oldIndex: (-1), newIndex: (-1) });
  const endPoint = api_alignment__get_segment_endpoint._getSegmentEndpoint(file, layoutSegment);
  const segmentNest = api_alignment_get_alignment_segment_nest.getAlignmentSegmentNest(layout);
  const zeroLengthLayoutSegment = segmentNest.RelatedObjects.at(-1);
  api_alignment__update_zero_length_segment_placement._updateZeroLengthSegmentPlacement(file, zeroLengthLayoutSegment, endPoint);
  const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
  if (curve) {
    api_alignment__add_segment_to_curve._addSegmentToCurve(file, layoutSegment, curve);
  }
  return endPoint;
}
