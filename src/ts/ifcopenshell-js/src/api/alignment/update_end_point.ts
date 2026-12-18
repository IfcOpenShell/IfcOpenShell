// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/update_end_point.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_add_zero_length_segment from "../../api/alignment/add_zero_length_segment.js";
import * as api_alignment_has_zero_length_segment from "../../api/alignment/has_zero_length_segment.js";
import * as util_placement from "../../util/placement.js";

export function updateEndPoint(file: ifcopenshell.File, curve: ifcopenshell.EntityInstance): any {
  const expectedTypes = ["IfcGradientCurve", "IfcSegmentedReferenceCurve"];
  if (!(expectedTypes.includes(curve.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received '${curve.isA()}`);
  }
  if (!(api_alignment_has_zero_length_segment.hasZeroLengthSegment(curve))) {
    api_alignment_add_zero_length_segment.addZeroLengthSegment(file, curve);
  }
  const zeroLengthSegment = curve.Segments.at(-1);
  if (!(curve.EndPoint)) {
    if (curve.isA("IfcGradientCurve")) {
      curve.EndPoint = file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) });
    } else {
      curve.EndPoint = file.create("IfcAxis2Placement3D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0, 0.0]]), Axis: file.create("IfcDirection", [[0.0, 0.0, 1.0]]) });
    }
  }
  const p = util_placement.getPlacement({ placement: zeroLengthSegment.Placement }).copy();
  const x = Number((p.get([0, 3]) as number));
  const y = Number((p.get([1, 3]) as number));
  const z = Number((p.get([2, 3]) as number));
  const rx = Number((p.get([0, 0]) as number));
  const ry = Number((p.get([1, 0]) as number));
  const rz = Number((p.get([2, 0]) as number));
  const ax = Number((p.get([0, 2]) as number));
  const ay = Number((p.get([1, 2]) as number));
  const az = Number((p.get([2, 2]) as number));
  if (curve.isA("IfcGradientCurve")) {
    curve.EndPoint.Location.Coordinates = [x, y];
    if (!(curve.EndPoint.RefDirection)) {
      curve.EndPoint.RefDirection = file.create("IfcDirection", [[1.0, 0.0]]);
    }
    curve.EndPoint.RefDirection.DirectionRatios = [rx, ry];
  } else {
    curve.EndPoint.Location.Coordinates = [x, y, z];
    if (!(curve.EndPoint.RefDirection)) {
      curve.EndPoint.RefDirection = file.create("IfcDirection", [[1.0, 0.0, 0.0]]);
    }
    if (!(curve.EndPoint.Axis)) {
      curve.EndPoint.Axis = file.create("IfcDirection", [[0.0, 0.0, 1.0]]);
    }
    curve.EndPoint.RefDirection.DirectionRatios = [rx, ry, rz];
    curve.EndPoint.Axis.DirectionRatios = [ax, ay, az];
  }
  return null;
}
