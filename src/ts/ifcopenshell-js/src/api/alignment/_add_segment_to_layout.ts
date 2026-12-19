// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_add_segment_to_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { _addSegmentToCurve } from "../../api/alignment/_add_segment_to_curve.js";
import { _getSegmentEndpoint } from "../../api/alignment/_get_segment_endpoint.js";
import { _updateZeroLengthSegmentPlacement } from "../../api/alignment/_update_zero_length_segment_placement.js";
import { getAlignmentSegmentNest } from "../../api/alignment/get_alignment_segment_nest.js";
import { getLayoutCurve } from "../../api/alignment/get_layout_curve.js";
import { assignObject } from "../../api/nest/assign_object.js";
import { reorderNesting } from "../../api/nest/reorder_nesting.js";
import * as np from "numpy-ts";

export function _addSegmentToLayout(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, layoutSegment: ifcopenshell.EntityInstance): np.NDArray | null {
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  if (!(layoutSegment.isA("IfcAlignmentSegment"))) {
    throw new Error(`Expected to see IfcAlignmentSegment, instead received ${layoutSegment.isA()}.`);
  }
  assignObject(file, [layoutSegment], layout);
  reorderNesting(file, layoutSegment, { oldIndex: (-1), newIndex: (-1) });
  const endPoint = _getSegmentEndpoint(file, layoutSegment);
  const segmentNest = getAlignmentSegmentNest(layout);
  const zeroLengthLayoutSegment = segmentNest.RelatedObjects.at(-1);
  _updateZeroLengthSegmentPlacement(file, zeroLengthLayoutSegment, endPoint);
  const curve = getLayoutCurve(layout);
  if (curve) {
    _addSegmentToCurve(file, layoutSegment, curve);
  }
  return endPoint;
}
