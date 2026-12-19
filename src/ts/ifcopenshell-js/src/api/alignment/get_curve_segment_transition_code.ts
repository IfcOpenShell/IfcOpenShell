// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_curve_segment_transition_code.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as geom from "../../geom/index.js";
import * as np from "numpy-ts";

export function getCurveSegmentTransitionCode(segment: ifcopenshell.EntityInstance, nextSegment: ifcopenshell.EntityInstance, options: { positionTolerance?: number; } = {}): string {
  let { positionTolerance = 0.001, } = options;
  let end: any, start: any;
  const expectedType = "IfcCurveSegment";
  if (!(segment.isA(expectedType))) {
    throw new Error(`Expected to see '${expectedType}', instead received '${segment.isA()}'.`);
  }
  if (!(nextSegment.isA(expectedType))) {
    throw new Error(`Expected to see '${expectedType}', instead received '${nextSegment.isA()}'.`);
  }
  if ((segment.UsingCurves.length !== 1)) {
    throw new Error("segment must belong to exactly one curve");
  }
  if ((nextSegment.UsingCurves.length !== 1)) {
    throw new Error("next_segment must belong to exactly one curve");
  }
  if ((segment.UsingCurves[0] !== nextSegment.UsingCurves[0])) {
    throw new Error("Both segments must belong to the same curve");
  }
  const settings = new geom.Settings();
  settings.set("compute-curvature", true);
  const segmentFn = geom.mapShape(settings, segment);
  const segmentEvaluator = geom.functionItemEvaluator(settings, segmentFn);
  const e = geom.evaluateAt(segmentEvaluator, geom.functionItemRange(segmentFn)[1]);
  end = np.stack(Array.from<any, any>(e, (row: any) => np.asarray(row)));
  const nextSegmentFn = geom.mapShape(settings, nextSegment);
  const nextSegmentEvaluator = geom.functionItemEvaluator(settings, nextSegmentFn);
  const s = geom.evaluateAt(nextSegmentEvaluator, geom.functionItemRange(nextSegmentFn)[0]);
  start = np.stack(Array.from<any, any>(s, (row: any) => np.asarray(row)));
  const samePosition = (np.allclose(end.slice(":3", "3"), start.slice(":3", "3"), undefined, positionTolerance) ? true : false);
  const sameGradient = (np.allclose(end.slice(":3", "0"), start.slice(":3", "0")) ? true : false);
  const sameCurvature = (np.allclose(end.slice("3:", ":3"), start.slice("3:", ":3")) ? true : false);
  let transitionCode = "";
  if (samePosition) {
    transitionCode = "CONTINUOUS";
    if (sameGradient) {
      transitionCode = "CONTSAMEGRADIENT";
      if (sameCurvature) {
        transitionCode = "CONTSAMEGRADIENTSAMECURVATURE";
      }
    }
  } else {
    transitionCode = "DISCONTINUOUS";
  }
  return transitionCode;
}
