// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_map_alignment_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__map_alignment_cant_segment from "../../api/alignment/_map_alignment_cant_segment.js";
import * as api_alignment__map_alignment_horizontal_segment from "../../api/alignment/_map_alignment_horizontal_segment.js";
import * as api_alignment__map_alignment_vertical_segment from "../../api/alignment/_map_alignment_vertical_segment.js";

export function _mapAlignmentSegment(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let mappedSegments: any;
  if (layout.isA("IfcAlignmentHorizontal")) {
    mappedSegments = api_alignment__map_alignment_horizontal_segment._mapAlignmentHorizontalSegment(file, segment);
  } else if (layout.isA("IfcAlignmentVertical")) {
    mappedSegments = api_alignment__map_alignment_vertical_segment._mapAlignmentVerticalSegment(file, segment);
  } else {
    mappedSegments = api_alignment__map_alignment_cant_segment._mapAlignmentCantSegment(file, segment, layout.RailHeadDistance);
  }
  return mappedSegments;
}
