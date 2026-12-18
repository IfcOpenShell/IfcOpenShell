// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_map_alignment_horizontal_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__get_cant_segment from "../../api/alignment/_get_cant_segment.js";
import * as geom from "../../geom/index.js";
import * as util_unit from "../../util/unit.js";

export const SPIRALS: any = ["CLOTHOID", "CUBIC", "HELMERTCURVE", "BLOSSCURVE", "COSINECURVE", "SINECURVE"];

export function _getCurveFactor(designParameters: ifcopenshell.EntityInstance): number {
  const startRadius = designParameters.StartRadiusOfCurvature;
  const endRadius = designParameters.EndRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const f = (((endRadius === 0.0) ? 0.0 : (length / endRadius)) - ((startRadius === 0.0) ? 0.0 : (length / startRadius)));
  return f;
}

export function _mapConstantCurvature(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  if ((designParameters.StartRadiusOfCurvature === 0.0)) {
    return _mapLine(file, designParameters);
  }
  return _mapCircularArc(file, designParameters);
}

export function _mapLine(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const parentCurve = file.create("IfcLine", { Pnt: file.create("IfcCartesianPoint", { Coordinates: [0.0, 0.0] }), Dir: file.create("IfcVector", { Orientation: file.create("IfcDirection", { DirectionRatios: [1.0, 0.0] }), Magnitude: 1.0 }) });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapCircularArc(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const parentCurve = file.create("IfcCircle", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), Radius: Math.abs(startRadius) });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [(length * (startRadius / Math.abs(startRadius)))]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapClothoid(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let offset: any;
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const endRadius = designParameters.EndRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const f = _getCurveFactor(designParameters);
  const A = ((length / Math.sqrt(Math.abs(f))) * (f / Math.abs(f)));
  const parentCurve = file.create("IfcClothoid", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), ClothoidConstant: A });
  if ((((Math.abs(startRadius) < Math.abs(endRadius)) && (startRadius !== 0.0)) || (endRadius === 0.0))) {
    offset = ((-length) - ((endRadius !== 0.0) ? ((length * startRadius) / (endRadius - startRadius)) : 0.0));
  } else {
    offset = ((startRadius !== 0.0) ? ((length * endRadius) / (startRadius - endRadius)) : 0.0);
  }
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [offset]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapCubic(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const endRadius = designParameters.EndRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  let offset = 0.0;
  const A0 = 0.0;
  const A1 = 0.0;
  const A2 = 0.0;
  let A3 = 0.0;
  if (((endRadius !== 0.0) && (startRadius !== 0.0) && (endRadius !== startRadius))) {
    const f = ((startRadius - endRadius) / endRadius);
    A3 = (f / ((6.0 * startRadius) * length));
    offset = (length / f);
  } else if ((endRadius !== 0.0)) {
    A3 = (1.0 / ((6.0 * endRadius) * length));
    offset = 0.0;
  } else if ((startRadius !== 0.0)) {
    A3 = ((-1.0) / ((6.0 * startRadius) * length));
    offset = (-length);
  }
  const parentCurve = file.create("IfcPolynomialCurve", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), CoefficientsX: [0.0, 1.0], CoefficientsY: [A0, A1, A2, A3] });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [offset]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapHelmertCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let angle1: any, angle2: any, point1: any, point2: any, x1: any, x2: any, y1: any, y2: any;
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const endRadius = designParameters.EndRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const f = _getCurveFactor(designParameters);
  const a01 = ((startRadius !== 0) ? ((0.0 * f) + (length / startRadius)) : 0.0);
  const a11 = (0.0 * f);
  const a21 = (2.0 * f);
  const A0_1 = ((a01 !== 0.0) ? (((length * Math.pow(Math.abs(a01), ((-1.0) / 1.0))) * a01) / Math.abs(a01)) : 0.0);
  const A1_1 = ((a11 !== 0.0) ? (((length * Math.pow(Math.abs(a11), ((-1.0) / 2.0))) * a11) / Math.abs(a11)) : 0.0);
  const A2_1 = ((a21 !== 0.0) ? (((length * Math.pow(Math.abs(a21), ((-1.0) / 3.0))) * a21) / Math.abs(a21)) : 0.0);
  point1 = geom.helmertCurvePoint(A0_1, A1_1, A2_1, (length / 2));
  [x1, y1, angle1] = point1;
  const parentCurve1 = file.create("IfcSecondOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), QuadraticTerm: A2_1, LinearTerm: ((A1_1 !== 0.0) ? A1_1 : null), ConstantTerm: ((A0_1 !== 0.0) ? A0_1 : null) });
  const curveSegment1 = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [(length / 2)]), ParentCurve: parentCurve1 });
  const a02 = (((-1.0) * f) + ((startRadius !== 0.0) ? (length / startRadius) : 0.0));
  const a12 = (4.0 * f);
  const a22 = ((-2.0) * f);
  const A0_2 = ((a02 !== 0.0) ? ((length * Math.pow(Math.abs(a02), ((-1.0) / 1.0))) * (a02 / Math.abs(a02))) : 0.0);
  const A1_2 = ((a12 !== 0.0) ? ((length * Math.pow(Math.abs(a12), ((-1.0) / 2.0))) * (a12 / Math.abs(a12))) : 0.0);
  const A2_2 = ((a22 !== 0.0) ? ((length * Math.pow(Math.abs(a22), ((-1.0) / 3.0))) * (a22 / Math.abs(a22))) : 0.0);
  point2 = geom.helmertCurvePoint(A0_2, A1_2, A2_2, (length / 2));
  [x2, y2, angle2] = point2;
  const anglep = (angle1 - angle2);
  const xp = ((x1 - (x2 * Math.cos(anglep))) + (y2 * Math.sin(anglep)));
  const yp = ((y1 - (x2 * Math.sin(anglep))) - (y2 * Math.cos(anglep)));
  const parentCurve2 = file.create("IfcSecondOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[xp, yp]]), RefDirection: file.create("IfcDirection", [[Math.cos(anglep), Math.sin(anglep)]]) }), QuadraticTerm: A2_2, LinearTerm: ((A1_2 !== 0.0) ? A1_2 : null), ConstantTerm: ((A0_2 !== 0.0) ? A0_2 : null) });
  const curveSegment2 = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[((startPoint.Coordinates[0] + (x1 * Math.cos(startDirection))) - (y1 * Math.sin(startDirection))), ((startPoint.Coordinates[1] + (x1 * Math.sin(startDirection))) + (y1 * Math.cos(startDirection)))]]), RefDirection: file.create("IfcDirection", [[Math.cos((startDirection + angle1)), Math.sin((startDirection + angle1))]]) }), SegmentStart: file.create("IfcLengthMeasure", [(length / 2)]), SegmentLength: file.create("IfcLengthMeasure", [(length / 2)]), ParentCurve: parentCurve2 });
  return [curveSegment1, curveSegment2];
}

export function _mapBlossCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const f = _getCurveFactor(designParameters);
  const a0 = ((startRadius !== 0.0) ? (length / startRadius) : 0.0);
  const a1 = 0.0;
  const a2 = (3.0 * f);
  const a3 = ((-2.0) * f);
  const A0 = ((a0 !== 0.0) ? ((length * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((length * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const A2 = ((a2 !== 0.0) ? ((length * Math.pow(Math.abs(a2), ((-1.0) / 3.0))) * (a2 / Math.abs(a2))) : 0.0);
  const A3 = ((a3 !== 0.0) ? ((length * Math.pow(Math.abs(a3), ((-1.0) / 4.0))) * (a3 / Math.abs(a3))) : 0.0);
  const parentCurve = file.create("IfcThirdOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), CubicTerm: A3, QuadraticTerm: ((A2 !== 0.0) ? A2 : null), LinearTerm: ((A1 !== 0.0) ? A1 : null), ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapCosineCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const f = _getCurveFactor(designParameters);
  const a0 = ((0.5 * f) + ((startRadius !== 0.0) ? (length / startRadius) : 0.0));
  const a1 = ((-0.5) * f);
  const A0 = ((a0 !== 0.0) ? ((length * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((length * Math.pow(Math.abs(a1), ((-1.0) / 1.0))) * (a1 / Math.abs(a1))) : 0.0);
  const parentCurve = file.create("IfcCosineSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), CosineTerm: A1, ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapSineCurve(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const f = _getCurveFactor(designParameters);
  const a0 = ((startRadius !== 0.0) ? (length / startRadius) : 0.0);
  const a1 = f;
  const a2 = ((-f) / (2.0 * Math.PI));
  const A0 = ((a0 !== 0.0) ? ((length * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((length * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const A2 = ((a2 !== 0.0) ? ((length * Math.pow(Math.abs(a2), ((-1.0) / 1.0))) * (a2 / Math.abs(a2))) : 0.0);
  const parentCurve = file.create("IfcSineSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), SineTerm: A2, LinearTerm: ((A1 !== 0.0) ? A1 : null), ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapVienneseBend(file: ifcopenshell.File, segment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let endCantLeft: any, endCantRight: any, railHeadDistance: any, startCantLeft: any, startCantRight: any;
  const designParameters = segment.DesignParameters;
  const startPoint = designParameters.StartPoint;
  let startDirection = designParameters.StartDirection;
  const startRadius = designParameters.StartRadiusOfCurvature;
  const length = designParameters.SegmentLength;
  const gravityCenterlineHeight = ((designParameters.GravityCenterLineHeight != null) ? designParameters.GravityCenterLineHeight : 0.0);
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  startDirection *= angleUnitScale;
  const transition = "DISCONTINUOUS";
  const cantSegment = api_alignment__get_cant_segment._getCantSegment(segment);
  if (cantSegment) {
    startCantLeft = cantSegment.DesignParameters.StartCantLeft;
    endCantLeft = (cantSegment.DesignParameters.EndCantLeft ? cantSegment.DesignParameters.EndCantLeft : 0.0);
    startCantRight = cantSegment.DesignParameters.StartCantRight;
    endCantRight = (cantSegment.DesignParameters.EndCantRight ? cantSegment.DesignParameters.EndCantRight : 0.0);
    const cantLayout = cantSegment.Nests[0].RelatingObject;
    railHeadDistance = cantLayout.RailHeadDistance;
  } else {
    startCantLeft = 0.0;
    endCantLeft = 0.0;
    startCantRight = 0.0;
    endCantRight = 0.0;
    railHeadDistance = 1.0;
  }
  const cantAngleStart = (railHeadDistance ? ((startCantRight - startCantLeft) / railHeadDistance) : 0.0);
  const cantAngleEnd = (railHeadDistance ? ((endCantRight - endCantLeft) / railHeadDistance) : 0.0);
  const cantFactor = (((-420.0) * (gravityCenterlineHeight / length)) * (cantAngleEnd - cantAngleStart));
  const f = _getCurveFactor(designParameters);
  if (((f === 0.0) && (cantFactor === 0.0))) {
    return _mapConstantCurvature(file, designParameters);
  }
  const a0 = ((startRadius !== 0.0) ? (length / startRadius) : 0.0);
  const a1 = 0.0;
  const a2 = (1.0 * cantFactor);
  const a3 = ((-4.0) * cantFactor);
  const a4 = ((5.0 * cantFactor) + (35.0 * f));
  const a5 = (((-2.0) * cantFactor) - (84.0 * f));
  const a6 = (70.0 * f);
  const a7 = ((-20.0) * f);
  const A0 = ((a0 !== 0.0) ? ((length * Math.pow(Math.abs(a0), ((-1.0) / 1.0))) * (a0 / Math.abs(a0))) : 0.0);
  const A1 = ((a1 !== 0.0) ? ((length * Math.pow(Math.abs(a1), ((-1.0) / 2.0))) * (a1 / Math.abs(a1))) : 0.0);
  const A2 = ((a2 !== 0.0) ? ((length * Math.pow(Math.abs(a2), ((-1.0) / 3.0))) * (a2 / Math.abs(a2))) : 0.0);
  const A3 = ((a3 !== 0.0) ? ((length * Math.pow(Math.abs(a3), ((-1.0) / 4.0))) * (a3 / Math.abs(a3))) : 0.0);
  const A4 = ((a4 !== 0.0) ? ((length * Math.pow(Math.abs(a4), ((-1.0) / 5.0))) * (a4 / Math.abs(a4))) : 0.0);
  const A5 = ((a5 !== 0.0) ? ((length * Math.pow(Math.abs(a5), ((-1.0) / 6.0))) * (a5 / Math.abs(a5))) : 0.0);
  const A6 = ((a6 !== 0.0) ? ((length * Math.pow(Math.abs(a6), ((-1.0) / 7.0))) * (a6 / Math.abs(a6))) : 0.0);
  const A7 = ((a7 !== 0.0) ? ((length * Math.pow(Math.abs(a7), ((-1.0) / 8.0))) * (a7 / Math.abs(a7))) : 0.0);
  const parentCurve = file.create("IfcSeventhOrderPolynomialSpiral", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), SepticTerm: A7, SexticTerm: ((A6 !== 0.0) ? A6 : null), QuinticTerm: ((A5 !== 0.0) ? A5 : null), QuarticTerm: ((A4 !== 0.0) ? A4 : null), CubicTerm: ((A3 !== 0.0) ? A3 : null), QuadraticTerm: ((A2 !== 0.0) ? A2 : null), LinearTerm: ((A1 !== 0.0) ? A1 : null), ConstantTerm: ((A0 !== 0.0) ? A0 : null) });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: startPoint, RefDirection: file.create("IfcDirection", [[Math.cos(startDirection), Math.sin(startDirection)]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [length]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapAlignmentHorizontalSegment(file: ifcopenshell.File, segment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let result: any;
  const expectedType = "IfcAlignmentSegment";
  if (!(segment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${segment.isA()}'.`);
  }
  const predefinedType = segment.DesignParameters.PredefinedType;
  if ((SPIRALS.includes(predefinedType) && (_getCurveFactor(segment.DesignParameters) === 0.0))) {
    result = _mapConstantCurvature(file, segment.DesignParameters);
  } else if ((predefinedType === "LINE")) {
    result = _mapLine(file, segment.DesignParameters);
  } else if ((predefinedType === "CIRCULARARC")) {
    result = _mapCircularArc(file, segment.DesignParameters);
  } else if ((predefinedType === "CLOTHOID")) {
    result = _mapClothoid(file, segment.DesignParameters);
  } else if ((predefinedType === "CUBIC")) {
    result = _mapCubic(file, segment.DesignParameters);
  } else if ((predefinedType === "HELMERTCURVE")) {
    result = _mapHelmertCurve(file, segment.DesignParameters);
  } else if ((predefinedType === "BLOSSCURVE")) {
    result = _mapBlossCurve(file, segment.DesignParameters);
  } else if ((predefinedType === "COSINECURVE")) {
    result = _mapCosineCurve(file, segment.DesignParameters);
  } else if ((predefinedType === "SINECURVE")) {
    result = _mapSineCurve(file, segment.DesignParameters);
  } else if ((predefinedType === "VIENNESEBEND")) {
    result = _mapVienneseBend(file, segment);
  } else {
    throw new Error(`Unexpected predefined type: '${predefinedType}'.`);
  }
  return result;
}
