// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_map_alignment_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { _mapAlignmentCantSegment } from "../../api/alignment/_map_alignment_cant_segment.js";
import { _mapAlignmentHorizontalSegment } from "../../api/alignment/_map_alignment_horizontal_segment.js";
import { _mapAlignmentVerticalSegment } from "../../api/alignment/_map_alignment_vertical_segment.js";

export function _mapAlignmentSegment(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let mappedSegments: any;
  if (layout.isA("IfcAlignmentHorizontal")) {
    mappedSegments = _mapAlignmentHorizontalSegment(file, segment);
  } else if (layout.isA("IfcAlignmentVertical")) {
    mappedSegments = _mapAlignmentVerticalSegment(file, segment);
  } else {
    mappedSegments = _mapAlignmentCantSegment(file, segment, layout.RailHeadDistance);
  }
  return mappedSegments;
}
