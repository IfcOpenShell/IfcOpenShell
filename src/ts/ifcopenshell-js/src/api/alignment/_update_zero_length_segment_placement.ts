// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_update_zero_length_segment_placement.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_layout from "../../api/alignment/get_layout.js";
import * as np from "numpy-ts";
import * as util_unit from "../../util/unit.js";

export function _cantCrossSlope(placement: np.NDArray): [number, number] {
  let Adx: any, Ady: any, Adz: any, Rdx: any, Rdz: any, cosPhi: any, sinPhi: any;
  [Rdx, Rdz] = [Number((placement.get([0, 0]) as number)), Number((placement.get([2, 0]) as number))];
  [Adx, Ady, Adz] = [Number((placement.get([0, 2]) as number)), Number((placement.get([1, 2]) as number)), Number((placement.get([2, 2]) as number))];
  [cosPhi, sinPhi] = [Ady, ((Rdx * Adz) - (Rdz * Adx))];
  const norm = Math.hypot(cosPhi, sinPhi);
  return [(cosPhi / norm), (sinPhi / norm)];
}

export function _updateZeroLengthSegmentPlacement(file: ifcopenshell.File, zeroLengthSegment: ifcopenshell.EntityInstance, placement: np.NDArray): void {
  let _: any, cosPhi: any, sinPhi: any, slope: any;
  const unitScale = util_unit.calculateUnitScale(file);
  const x = (Number((placement.get([0, 3]) as number)) / unitScale);
  const y = (Number((placement.get([1, 3]) as number)) / unitScale);
  const z = (Number((placement.get([2, 3]) as number)) / unitScale);
  const Rdx = Number((placement.get([0, 0]) as number));
  const Rdy = Number((placement.get([1, 0]) as number));
  const Rdz = Number((placement.get([2, 0]) as number));
  if (zeroLengthSegment.isA("IfcCurveSegment")) {
    if (zeroLengthSegment.Placement.isA("IfcAxis2Placement2D")) {
      zeroLengthSegment.Placement.Location.Coordinates = [x, y];
      zeroLengthSegment.Placement.RefDirection.DirectionRatios = [Rdx, Rdy];
    } else {
      [cosPhi, sinPhi] = _cantCrossSlope(placement);
      zeroLengthSegment.Placement.Location.Coordinates = [x, y, z];
      zeroLengthSegment.Placement.RefDirection.DirectionRatios = [Rdx, Rdz, 0.0];
      zeroLengthSegment.Placement.Axis.DirectionRatios = [0.0, cosPhi, sinPhi];
    }
  } else if (zeroLengthSegment.DesignParameters.isA("IfcAlignmentHorizontalSegment")) {
    zeroLengthSegment.DesignParameters.StartPoint.Coordinates = [x, y];
    zeroLengthSegment.DesignParameters.StartDirection = Math.atan((Rdy / Rdx));
  } else if (zeroLengthSegment.DesignParameters.isA("IfcAlignmentVerticalSegment")) {
    zeroLengthSegment.DesignParameters.StartDistAlong = x;
    zeroLengthSegment.DesignParameters.StartHeight = y;
    zeroLengthSegment.DesignParameters.StartGradient = (Rdy / Rdx);
    zeroLengthSegment.DesignParameters.EndGradient = zeroLengthSegment.DesignParameters.StartGradient;
  } else {
    [slope, _] = _cantCrossSlope(placement);
    const layout = api_alignment_get_layout.getLayout(zeroLengthSegment);
    const railhead = layout.RailHeadDistance;
    zeroLengthSegment.DesignParameters.StartDistAlong = x;
    zeroLengthSegment.DesignParameters.StartCantLeft = (y - ((slope * railhead) / 2.0));
    zeroLengthSegment.DesignParameters.StartCantRight = (y + ((slope * railhead) / 2.0));
    zeroLengthSegment.DesignParameters.EndCantLeft = zeroLengthSegment.DesignParameters.StartCantLeft;
    zeroLengthSegment.DesignParameters.EndCantRight = zeroLengthSegment.DesignParameters.StartCantRight;
  }
}
