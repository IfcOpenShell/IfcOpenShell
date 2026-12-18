// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_add_segment_to_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__get_segment_endpoint from "../../api/alignment/_get_segment_endpoint.js";
import * as api_alignment__map_alignment_cant_segment from "../../api/alignment/_map_alignment_cant_segment.js";
import * as api_alignment__map_alignment_horizontal_segment from "../../api/alignment/_map_alignment_horizontal_segment.js";
import * as api_alignment__map_alignment_vertical_segment from "../../api/alignment/_map_alignment_vertical_segment.js";
import * as api_alignment__update_curve_segment_transition_code from "../../api/alignment/_update_curve_segment_transition_code.js";
import * as api_alignment__update_zero_length_segment_placement from "../../api/alignment/_update_zero_length_segment_placement.js";
import * as api_alignment_has_zero_length_segment from "../../api/alignment/has_zero_length_segment.js";
import * as geom from "../../geom/index.js";
import * as np from "numpy-ts";

export function _addCurveSegmentToCompositeCurve(file: ifcopenshell.File, layoutSegment: ifcopenshell.EntityInstance, curveSegment: ifcopenshell.EntityInstance, compositeCurve: ifcopenshell.EntityInstance): np.NDArray | null {
  if ((0 < curveSegment.UsingCurves.length)) {
    throw new Error("IfcCurveSegment cannot belong to other curves");
  }
  let prevSegment = null;
  let zeroLengthSegment = null;
  const settings = new geom.Settings();
  if (((compositeCurve.Segments == null) || (0 === compositeCurve.Segments.length))) {
    if ((compositeCurve.Segments == null)) {
      compositeCurve.Segments = [];
    }
    curveSegment.Transition = "DISCONTINUOUS";
    compositeCurve.Segments = [...(compositeCurve.Segments ?? []), ...[curveSegment]];
    if (!((curveSegment.UsingCurves.length === 1))) throw new Error("AssertionError: len(curve_segment.UsingCurves) == 1");
  } else {
    zeroLengthSegment = (api_alignment_has_zero_length_segment.hasZeroLengthSegment(compositeCurve) ? compositeCurve.Segments.at(-1) : null);
    if ((zeroLengthSegment && (1 < compositeCurve.Segments.length))) {
      prevSegment = compositeCurve.Segments.at(-2);
    } else if ((zeroLengthSegment == null)) {
      prevSegment = compositeCurve.Segments.at(-1);
    }
    curveSegment.Transition = "DISCONTINUOUS";
    let segments = compositeCurve.Segments.slice(0, (-1));
    if (zeroLengthSegment) {
      segments.push(...[curveSegment, zeroLengthSegment]);
      compositeCurve.Segments = [];
      compositeCurve.Segments = [...(compositeCurve.Segments ?? []), ...segments];
    } else {
      compositeCurve.Segments = [...(compositeCurve.Segments ?? []), ...[curveSegment]];
    }
  }
  if (prevSegment) {
    api_alignment__update_curve_segment_transition_code._updateCurveSegmentTransitionCode(prevSegment, curveSegment);
  }
  const endPoint = api_alignment__get_segment_endpoint._getSegmentEndpoint(file, layoutSegment);
  if (zeroLengthSegment) {
    api_alignment__update_zero_length_segment_placement._updateZeroLengthSegmentPlacement(file, zeroLengthSegment, endPoint);
    api_alignment__update_curve_segment_transition_code._updateCurveSegmentTransitionCode(curveSegment, zeroLengthSegment);
  }
  return endPoint;
}

export function _addSegmentToCurve(file: ifcopenshell.File, layoutSegment: ifcopenshell.EntityInstance, curve: ifcopenshell.EntityInstance): np.NDArray | null {
  let mappedSegments: any;
  const expectedTypes = ["IfcAlignmentSegment"];
  if (!(expectedTypes.includes(layoutSegment.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received '${layoutSegment.isA()}`);
  }
  if ((layoutSegment.DesignParameters.isA("IfcAlignmentHorizontalSegment") && !(curve.isA("IfcCompositeCurve")))) {
    throw new Error(`Expected to see IfcCompositeCurve, instead received '${curve.isA()}'.`);
  } else if ((layoutSegment.DesignParameters.isA("IfcAlignmentVerticalSegment") && !(curve.isA("IfcGradientCurve")))) {
    throw new Error(`Expected to see IfcGradientCurve, instead received '${curve.isA()}'.`);
  } else if ((layoutSegment.DesignParameters.isA("IfcAlignmentCantSegment") && !(curve.isA("IfcSegmentedReferenceCurve")))) {
    throw new Error(`Expected to see IfcSegmentedReferenceCurve, instead received '${curve.isA()}'.`);
  }
  const expectedType = "IfcCompositeCurve";
  if (!(curve.isA(expectedType))) {
    throw new Error(`Expected to see ${expectedType}, instead received ${curve.isA()}.`);
  }
  if (layoutSegment.DesignParameters.isA("IfcAlignmentHorizontalSegment")) {
    mappedSegments = api_alignment__map_alignment_horizontal_segment._mapAlignmentHorizontalSegment(file, layoutSegment);
  } else if (layoutSegment.DesignParameters.isA("IfcAlignmentVerticalSegment")) {
    mappedSegments = api_alignment__map_alignment_vertical_segment._mapAlignmentVerticalSegment(file, layoutSegment);
  } else if (layoutSegment.DesignParameters.isA("IfcAlignmentCantSegment")) {
    const cantLayout = layoutSegment.Nests[0].RelatingObject;
    mappedSegments = api_alignment__map_alignment_cant_segment._mapAlignmentCantSegment(file, layoutSegment, cantLayout.RailHeadDistance);
  } else {
    if (!(false)) throw new Error("AssertionError: False");
  }
  let endPoint = undefined;
  for (const mappedSegment of mappedSegments) {
    if (mappedSegment) {
      endPoint = _addCurveSegmentToCompositeCurve(file, layoutSegment, mappedSegment, curve);
    }
  }
  if (!((endPoint !== undefined))) throw new Error("AssertionError: end_point is not ...");
  return endPoint;
}

export function _addSegmentsToCurve(file: ifcopenshell.File, layoutSegments: Array<ifcopenshell.EntityInstance>, curve: ifcopenshell.EntityInstance, endPoint: np.NDArray): void {
  let curveSegment: any, mappedSegments: any, prevSegment: any;
  const newSegments = [];
  for (const layoutSegment of layoutSegments) {
    if (layoutSegment.DesignParameters.isA("IfcAlignmentHorizontalSegment")) {
      mappedSegments = api_alignment__map_alignment_horizontal_segment._mapAlignmentHorizontalSegment(file, layoutSegment);
    } else if (layoutSegment.DesignParameters.isA("IfcAlignmentVerticalSegment")) {
      mappedSegments = api_alignment__map_alignment_vertical_segment._mapAlignmentVerticalSegment(file, layoutSegment);
    } else {
      const cantLayout = layoutSegment.Nests[0].RelatingObject;
      mappedSegments = api_alignment__map_alignment_cant_segment._mapAlignmentCantSegment(file, layoutSegment, cantLayout.RailHeadDistance);
    }
    newSegments.push(...(Array.from<any>(mappedSegments).filter((s: any) => s) as any));
  }
  if (!(newSegments.length > 0)) {
    return null;
  }
  const segments = Array.from<any>((curve.Segments ?? []));
  const zeroLengthSegment = ((segments.length > 0 && api_alignment_has_zero_length_segment.hasZeroLengthSegment(curve)) ? segments.pop() : null);
  const previous = segments.slice((-1));
  for (curveSegment of newSegments) {
    curveSegment.Transition = "DISCONTINUOUS";
  }
  curve.Segments = [...(Array.from<any>([...segments, ...newSegments]) as any), ...(zeroLengthSegment ? [zeroLengthSegment] : [])];
  const chain = [...previous, ...newSegments];
  for ([prevSegment, curveSegment] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(chain), Array.from<any>(chain.slice(1)))) {
    api_alignment__update_curve_segment_transition_code._updateCurveSegmentTransitionCode(prevSegment, curveSegment);
  }
  if (zeroLengthSegment) {
    api_alignment__update_zero_length_segment_placement._updateZeroLengthSegmentPlacement(file, zeroLengthSegment, endPoint);
    api_alignment__update_curve_segment_transition_code._updateCurveSegmentTransitionCode(newSegments.at(-1), zeroLengthSegment);
  }
}
