// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/update_alignment_parameter_segment_tags.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__get_key_point_tag from "../../api/alignment/_get_key_point_tag.js";
import * as api_alignment__get_segment_start_point_label from "../../api/alignment/_get_segment_start_point_label.js";
import * as api_alignment_get_alignment from "../../api/alignment/get_alignment.js";
import * as api_alignment_get_alignment_start_station from "../../api/alignment/get_alignment_start_station.js";
import * as api_alignment_get_layout_segments from "../../api/alignment/get_layout_segments.js";
import * as api_alignment_has_zero_length_segment from "../../api/alignment/has_zero_length_segment.js";

export function updateAlignmentParameterSegmentTags(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, options: { labelEndTag?: boolean; } = {}): void {
  let { labelEndTag = false, } = options;
  let label: any, station: any;
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  const alignment = api_alignment_get_alignment.getAlignment(layout);
  if ((alignment == null)) {
    throw new Error(`${layout.isA()} #${layout.id()} is not nested under an IfcAlignment.`);
  }
  let segments = Array.from<any>(api_alignment_get_layout_segments.getLayoutSegments(layout));
  if ((segments.length > 0 && api_alignment_has_zero_length_segment.hasZeroLengthSegment(layout))) {
    segments = segments.slice(0, (-1));
  }
  if (!(segments.length > 0)) {
    return null;
  }
  const startStation = api_alignment_get_alignment_start_station.getAlignmentStartStation(file, alignment);
  const isHorizontal = layout.isA("IfcAlignmentHorizontal");
  let distanceAlong = 0.0;
  let prevSegment = null;
  for (const segment of segments) {
    const dp = segment.DesignParameters;
    const segDistanceAlong = (isHorizontal ? distanceAlong : dp.StartDistAlong);
    label = api_alignment__get_segment_start_point_label._getSegmentStartPointLabel(prevSegment, segment);
    station = (startStation + segDistanceAlong);
    const tag = api_alignment__get_key_point_tag._getKeyPointTag(file, label, station);
    dp.StartTag = tag;
    if (((prevSegment != null) && labelEndTag)) {
      prevSegment.DesignParameters.EndTag = tag;
    }
    if (isHorizontal) {
      distanceAlong += dp.SegmentLength;
    } else {
      distanceAlong = (dp.StartDistAlong + dp.HorizontalLength);
    }
    prevSegment = segment;
  }
  if (labelEndTag) {
    label = api_alignment__get_segment_start_point_label._getSegmentStartPointLabel(prevSegment, null);
    station = (startStation + distanceAlong);
    prevSegment.DesignParameters.EndTag = api_alignment__get_key_point_tag._getKeyPointTag(file, label, station);
  }
}
