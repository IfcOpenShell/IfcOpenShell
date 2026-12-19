// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_map_alignment_cant_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function _getAxis(file: ifcopenshell.File, Ds: number, railHeadDistance: number): ifcopenshell.EntityInstance {
  const Dh = railHeadDistance;
  const Dy = (2 * Ds);
  const Dz = Math.sqrt(((Dh * Dh) - (Dy * Dy)));
  return file.create("IfcDirection", [[0.0, (Dy / Dh), (Dz / Dh)]]);
}

export function _hasConstantSuperelevation(designParameters: ifcopenshell.EntityInstance): boolean {
  const p = designParameters;
  const endLeft = ((p.EndCantLeft != null) ? p.EndCantLeft : p.StartCantLeft);
  const endRight = ((p.EndCantRight != null) ? p.EndCantRight : p.StartCantRight);
  return ((p.StartCantLeft + p.StartCantRight) === (endLeft + endRight));
}

export function _getStartAxis(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): ifcopenshell.EntityInstance {
  return _getAxis(file, (0.5 * (designParameters.StartCantRight - designParameters.StartCantLeft)), railHeadDistance);
}

export function _getMiddleAxis(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): ifcopenshell.EntityInstance {
  const p = designParameters;
  const startAngle = Math.asin(((p.StartCantRight - p.StartCantLeft) / railHeadDistance));
  const endAngle = Math.asin(((p.EndCantRight - p.EndCantLeft) / railHeadDistance));
  return _getAxis(file, ((0.5 * railHeadDistance) * Math.sin((0.5 * (startAngle + endAngle)))), railHeadDistance);
}

export function _mapConstantCant(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Ds = (0.5 * (Dsl + Dsr));
  const transition = "DISCONTINUOUS";
  const parentCurve = file.create("IfcLine", { Pnt: file.create("IfcCartesianPoint", [[0.0, 0.0]]), Dir: file.create("IfcVector", { Orientation: file.create("IfcDirection", [[1.0, 0.0]]), Magnitude: 1.0 }) });
  const startPoint = file.create("IfcCartesianPoint", [[distAlong, Ds, 0.0]]);
  const startDirection = 0.0;
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapLinearTransition(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Del = designParameters.EndCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Der = designParameters.EndCantRight;
  const Ds = (0.5 * (Dsl + Dsr));
  const De = (0.5 * (Del + Der));
  const f = (De - Ds);
  const a0 = Ds;
  const a1 = f;
  const transition = "DISCONTINUOUS";
  const A0 = ((a0 !== 0.0) ? ((Math.pow(length, (2.0 / 1.0)) * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((Math.pow(length, (3.0 / 2.0)) * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const parentCurveLocation = file.create("IfcCartesianPoint", [[0.0, 0.0]]);
  const parentCurve = file.create("IfcClothoid", { Position: file.create("IfcAxis2Placement2D", { Location: parentCurveLocation, RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), ClothoidConstant: A1 });
  const startPoint = file.create("IfcCartesianPoint", [[distAlong, ((A0 !== 0.0) ? (Math.pow(length, (2.0 / 1.0)) / A0) : 0.0), 0.0]]);
  const startDirection = Math.atan(((A1 * Math.pow(length, (2.0 / 1.0))) / Math.abs(Math.pow(A1, (3.0 / 1.0)))));
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapHelmertCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Del = designParameters.EndCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Der = designParameters.EndCantRight;
  const Ds = (Dsl + Dsr);
  const De = (Del + Der);
  const f = (De - Ds);
  const transition = "DISCONTINUOUS";
  const a01 = (2.0 * Ds);
  const a11 = 0.0;
  const a21 = (4.0 * f);
  const A0_1 = ((a01 !== 0.0) ? ((Math.pow(length, (2.0 / 1.0)) * Math.pow(Math.abs(a01), ((-1.0) / 1.0))) * (a01 / Math.abs(a01))) : 0.0);
  const A1_1 = ((a11 !== 0.0) ? ((Math.pow(length, (3.0 / 2.0)) * Math.pow(Math.abs(a11), ((-1.0) / 2.0))) * (a11 / Math.abs(a11))) : 0.0);
  const A2_1 = ((a21 !== 0.0) ? ((Math.pow(length, (4.0 / 3.0)) * Math.pow(Math.abs(a21), ((-1.0) / 3.0))) * (a21 / Math.abs(a21))) : 0.0);
  const parentCurve1 = file.create("IfcSecondOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), QuadraticTerm: A2_1, LinearTerm: ((A1_1 !== 0.0) ? A1_1 : null), ConstantTerm: ((A0_1 !== 0.0) ? A0_1 : null) });
  const startPoint1 = file.create("IfcCartesianPoint", [[distAlong, (Ds / 2.0), 0.0]]);
  const startDirection1 = 0.0;
  const curveSegment1 = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint1, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection1), Math.sin(startDirection1), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [(length / 2.0)]), ParentCurve: parentCurve1 });
  const a02 = (((-2.0) * f) + (2.0 * Ds));
  const a12 = (8.0 * f);
  const a22 = ((-4.0) * f);
  const A0_2 = ((a02 !== 0.0) ? ((Math.pow(length, (2.0 / 1.0)) * Math.pow(Math.abs(a02), ((-1.0) / 1.0))) * (a02 / Math.abs(a02))) : 0.0);
  const A1_2 = ((a12 !== 0.0) ? ((Math.pow(length, (3.0 / 2.0)) * Math.pow(Math.abs(a12), ((-1.0) / 2.0))) * (a12 / Math.abs(a12))) : 0.0);
  const A2_2 = ((a22 !== 0.0) ? ((Math.pow(length, (4.0 / 3.0)) * Math.pow(Math.abs(a22), ((-1.0) / 3.0))) * (a22 / Math.abs(a22))) : 0.0);
  const parentCurve2 = file.create("IfcSecondOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), QuadraticTerm: A2_2, LinearTerm: ((A1_2 !== 0.0) ? A1_2 : null), ConstantTerm: ((A0_2 !== 0.0) ? A0_2 : null) });
  const startPoint2 = file.create("IfcCartesianPoint", [[(distAlong + (length / 2.0)), ((Ds / 2.0) + (f / 4.0)), 0.0]]);
  const slope = (Math.pow((length / 2.0), 2.0) * ((2.0 * (length / 2.0)) / (A2_1 ** 3.0)));
  const startDirection2 = Math.atan(slope);
  const curveSegment2 = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint2, Axis: _getMiddleAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection2), Math.sin(startDirection2), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [(length / 2.0)]), SegmentLength: file.create("IfcLengthMeasure", [(length / 2.0)]), ParentCurve: parentCurve2 });
  return [curveSegment1, curveSegment2];
}

export function _mapBlossCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Del = designParameters.EndCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Der = designParameters.EndCantRight;
  const Ds = (0.5 * (Dsl + Dsr));
  const De = (0.5 * (Del + Der));
  const f = (De - Ds);
  const a0 = Ds;
  const a1 = 0.0;
  const a2 = (3.0 * f);
  const a3 = ((-2.0) * f);
  const transition = "DISCONTINUOUS";
  const A0 = ((a0 !== 0.0) ? ((Math.pow(length, (2.0 / 1.0)) * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((Math.pow(length, (3.0 / 2.0)) * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const A2 = ((a2 !== 0.0) ? ((Math.pow(length, (4.0 / 3.0)) * Math.pow(Math.abs(a2), ((-1.0) / 3.0))) * (a2 / Math.abs(a2))) : 0.0);
  const A3 = ((a3 !== 0.0) ? ((Math.pow(length, (5.0 / 4.0)) * Math.pow(Math.abs(a3), ((-1.0) / 4.0))) * (a3 / Math.abs(a3))) : 0.0);
  const parentCurve = file.create("IfcThirdOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), CubicTerm: A3, QuadraticTerm: ((A2 !== 0.0) ? A2 : null), LinearTerm: ((A1 !== 0.0) ? A1 : null), ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const startPoint = file.create("IfcCartesianPoint", [[distAlong, Ds, 0.0]]);
  const startDirection = 0.0;
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapCosineCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Del = designParameters.EndCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Der = designParameters.EndCantRight;
  const Ds = (0.5 * (Dsl + Dsr));
  const De = (0.5 * (Del + Der));
  const f = (De - Ds);
  const a0 = (Ds + (0.5 * f));
  const a1 = ((-0.5) * f);
  const A0 = ((a0 !== 0.0) ? ((Math.pow(length, 2.0) * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((Math.pow(length, 2.0) * Math.pow(Math.abs(a1), ((-1.0) / 1.0))) * (a1 / Math.abs(a1))) : 0.0);
  const transition = "DISCONTINUOUS";
  const parentCurve = file.create("IfcCosineSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), CosineTerm: A1, ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const startPoint = file.create("IfcCartesianPoint", [[distAlong, Ds, 0.0]]);
  const startDirection = 0.0;
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapSineCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Del = designParameters.EndCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Der = designParameters.EndCantRight;
  const Ds = (0.5 * (Dsl + Dsr));
  const De = (0.5 * (Del + Der));
  const f = (De - Ds);
  const a0 = Ds;
  const a1 = f;
  const a2 = ((-(1.0 / (2.0 * Math.PI))) * f);
  const A0 = ((a0 !== 0.0) ? ((Math.pow(length, 2.0) * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((Math.pow(length, 1.5) * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const A2 = ((a2 !== 0.0) ? ((Math.pow(length, 2.0) * Math.pow(Math.abs(a2), ((-1.0) / 1.0))) * (a2 / Math.abs(a2))) : 0.0);
  const transition = "DISCONTINUOUS";
  const parentCurve = file.create("IfcSineSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), SineTerm: A2, LinearTerm: ((A1 !== 0) ? A1 : null), ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const startPoint = file.create("IfcCartesianPoint", [[distAlong, Ds, 0.0]]);
  const startDirection = 0.0;
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapVienneseBend(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  const distAlong = designParameters.StartDistAlong;
  const length = designParameters.HorizontalLength;
  const Dsl = designParameters.StartCantLeft;
  const Del = designParameters.EndCantLeft;
  const Dsr = designParameters.StartCantRight;
  const Der = designParameters.EndCantRight;
  const Ds = (0.5 * (Dsl + Dsr));
  const De = (0.5 * (Del + Der));
  const f = (De - Ds);
  const a0 = Ds;
  const a1 = 0.0;
  const a2 = (0.0 * f);
  const a3 = (0.0 * f);
  const a4 = (35.0 * f);
  const a5 = ((-84.0) * f);
  const a6 = (70.0 * f);
  const a7 = ((-20.0) * f);
  const transition = "DISCONTINUOUS";
  const A0 = ((a0 !== 0.0) ? ((Math.pow(length, (2.0 / 1.0)) * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((Math.pow(length, (3.0 / 2.0)) * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const A2 = ((a2 !== 0.0) ? ((Math.pow(length, (4.0 / 3.0)) * Math.pow(Math.abs(a2), ((-1.0) / 3.0))) * (a2 / Math.abs(a2))) : 0.0);
  const A3 = ((a3 !== 0.0) ? ((Math.pow(length, (5.0 / 4.0)) * Math.pow(Math.abs(a3), ((-1.0) / 4.0))) * (a3 / Math.abs(a3))) : 0.0);
  const A4 = ((a4 !== 0.0) ? ((Math.pow(length, (6.0 / 5.0)) * Math.pow(Math.abs(a4), ((-1.0) / 5.0))) * (a4 / Math.abs(a4))) : 0.0);
  const A5 = ((a5 !== 0.0) ? ((Math.pow(length, (7.0 / 6.0)) * Math.pow(Math.abs(a5), ((-1.0) / 6.0))) * (a5 / Math.abs(a5))) : 0.0);
  const A6 = ((a6 !== 0.0) ? ((Math.pow(length, (8.0 / 7.0)) * Math.pow(Math.abs(a6), ((-1.0) / 7.0))) * (a6 / Math.abs(a6))) : 0.0);
  const A7 = ((a7 !== 0.0) ? ((Math.pow(length, (9.0 / 8.0)) * Math.pow(Math.abs(a7), ((-1.0) / 8.0))) * (a7 / Math.abs(a7))) : 0.0);
  const parentCurve = file.create("IfcSeventhOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), SepticTerm: A7, SexticTerm: ((A6 !== 0.0) ? A6 : null), QuinticTerm: ((A5 !== 0.0) ? A5 : null), QuarticTerm: ((A4 !== 0.0) ? A4 : null), CubicTerm: ((A3 !== 0.0) ? A3 : null), QuadraticTerm: ((A2 !== 0.0) ? A2 : null), LinearTerm: ((A1 !== 0.0) ? A1 : null), ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const startPoint = file.create("IfcCartesianPoint", [[distAlong, Ds, 0.0]]);
  const startDirection = 0.0;
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement3D", { Location: startPoint, Axis: _getStartAxis(file, designParameters, railHeadDistance), RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection), 0.0]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapAlignmentCantSegment(file: ifcopenshell.File, segment: ifcopenshell.EntityInstance, railHeadDistance: number): Array<ifcopenshell.EntityInstance> {
  let result: any;
  const expectedType = "IfcAlignmentSegment";
  if (!(segment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${segment.isA()}'.`);
  }
  const predefinedType = segment.DesignParameters.PredefinedType;
  if (((predefinedType === "CONSTANTCANT") || _hasConstantSuperelevation(segment.DesignParameters))) {
    result = _mapConstantCant(file, segment.DesignParameters, railHeadDistance);
  } else if ((predefinedType === "LINEARTRANSITION")) {
    result = _mapLinearTransition(file, segment.DesignParameters, railHeadDistance);
  } else if ((predefinedType === "HELMERTCURVE")) {
    result = _mapHelmertCurve(file, segment.DesignParameters, railHeadDistance);
  } else if ((predefinedType === "BLOSSCURVE")) {
    result = _mapBlossCurve(file, segment.DesignParameters, railHeadDistance);
  } else if ((predefinedType === "COSINECURVE")) {
    result = _mapCosineCurve(file, segment.DesignParameters, railHeadDistance);
  } else if ((predefinedType === "SINECURVE")) {
    result = _mapSineCurve(file, segment.DesignParameters, railHeadDistance);
  } else if ((predefinedType === "VIENNESEBEND")) {
    result = _mapVienneseBend(file, segment.DesignParameters, railHeadDistance);
  } else {
    throw new Error(`Unexpected predefined type: '${predefinedType}'.`);
  }
  return result;
}
