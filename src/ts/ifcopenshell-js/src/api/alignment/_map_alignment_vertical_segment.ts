// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_map_alignment_vertical_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function _polynomialLength(A: number, B: number, C: number, L: number): number {
  const a = ((4.0 * C) * C);
  const b = ((4.0 * B) * C);
  const c = ((B * B) + 1);
  function v1(a: number, b: number, c: number, x: number): number {
    return ((b + ((2.0 * a) * x)) / (4.0 * a));
  }

  function v2(a: number, b: number, c: number, x: number): number {
    return Math.sqrt(((((a * x) * x) + (b * x)) + c));
  }

  function v3(a: number, b: number, c: number, x: number): number {
    return ((((4.0 * a) * c) - (b * b)) / (8.0 * Math.pow(a, 1.5)));
  }

  function v4(a: number, b: number, c: number, x: number): number {
    return Math.log(Math.abs(((((2.0 * a) * x) + b) + (2.0 * Math.sqrt((a * ((((a * x) * x) + (b * x)) + c)))))));
  }

  function fn(a: number, b: number, c: number, x: number): number {
    return ((v1(a, b, c, x) * v2(a, b, c, x)) + (v3(a, b, c, x) * v4(a, b, c, x)));
  }

  const curveLength = (fn(a, b, c, L) - fn(a, b, c, 0));
  return curveLength;
}

export function _mapConstantGradient(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startDistanceAlong = designParameters.StartDistAlong;
  const horizontalLength = designParameters.HorizontalLength;
  const startHeight = designParameters.StartHeight;
  const startGradient = designParameters.StartGradient;
  const transition = "DISCONTINUOUS";
  const parentCurve = file.create("IfcLine", { Pnt: file.create("IfcCartesianPoint", [[0.0, 0.0]]), Dir: file.create("IfcVector", { Orientation: file.create("IfcDirection", { DirectionRatios: [1.0, 0.0] }), Magnitude: 1.0 }) });
  const dx = Math.cos(Math.atan(startGradient));
  const dy = Math.sin(Math.atan(startGradient));
  const curveSegmentLength = (horizontalLength / dx);
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[startDistanceAlong, startHeight]]), RefDirection: file.create("IfcDirection", [[dx, dy]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [curveSegmentLength]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapParabolicArc(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const startDistanceAlong = designParameters.StartDistAlong;
  const horizontalLength = designParameters.HorizontalLength;
  const startHeight = designParameters.StartHeight;
  const startGradient = designParameters.StartGradient;
  const endGradient = designParameters.EndGradient;
  const transition = "DISCONTINUOUS";
  const A = startHeight;
  const B = startGradient;
  const C = ((endGradient - startGradient) / (2.0 * horizontalLength));
  const parentCurve = file.create("IfcPolynomialCurve", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), CoefficientsX: [0.0, 1.0], CoefficientsY: [A, B, C] });
  const dx = Math.cos(Math.atan(startGradient));
  const dy = Math.sin(Math.atan(startGradient));
  const curveSegmentLength = _polynomialLength(A, B, C, horizontalLength);
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[startDistanceAlong, startHeight]]), RefDirection: file.create("IfcDirection", [[dx, dy]]) }), SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [curveSegmentLength]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapCircularArc(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let radius: any, x: any, y: any;
  const startDistanceAlong = designParameters.StartDistAlong;
  const horizontalLength = designParameters.HorizontalLength;
  const startHeight = designParameters.StartHeight;
  const startGradient = designParameters.StartGradient;
  const endGradient = designParameters.EndGradient;
  const transition = "DISCONTINUOUS";
  let startAngle = Math.atan(startGradient);
  let endAngle = Math.atan(endGradient);
  const dx = Math.cos(startAngle);
  const dy = Math.sin(startAngle);
  if ((startAngle < endAngle)) {
    radius = (horizontalLength / (Math.sin(endAngle) - Math.sin(startAngle)));
    x = ((-radius) * Math.sin(startAngle));
    y = (radius * Math.cos(startAngle));
    startAngle += ((3.0 * Math.PI) / 2.0);
    endAngle += ((3.0 * Math.PI) / 2.0);
  } else {
    radius = (horizontalLength / (Math.sin(startAngle) - Math.sin(endAngle)));
    x = (radius * Math.sin(startAngle));
    y = ((-radius) * Math.cos(startAngle));
    startAngle += (Math.PI / 2.0);
    endAngle += (Math.PI / 2.0);
  }
  const parentCurve = file.create("IfcCircle", { Position: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[x, y]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) }), Radius: radius });
  const curveSegment = file.create("IfcCurveSegment", { Transition: transition, Placement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[startDistanceAlong, startHeight]]), RefDirection: file.create("IfcDirection", [[dx, dy]]) }), SegmentStart: file.create("IfcLengthMeasure", [(radius * startAngle)]), SegmentLength: file.create("IfcLengthMeasure", [(radius * (endAngle - startAngle))]), ParentCurve: parentCurve });
  return [curveSegment, null];
}

export function _mapClothoid(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  throw new Error("mapping for IfcVerticalSegment.CLOTHOID not implemented");
}

export function _mapAlignmentVerticalSegment(file: ifcopenshell.File, segment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let result: any;
  const expectedType = "IfcAlignmentSegment";
  if (!(segment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${segment.isA()}'.`);
  }
  const predefinedType = segment.DesignParameters.PredefinedType;
  if (((predefinedType === "CONSTANTGRADIENT") || (["PARABOLICARC", "CIRCULARARC"].includes(predefinedType as any) && (segment.DesignParameters.StartGradient === segment.DesignParameters.EndGradient)))) {
    result = _mapConstantGradient(file, segment.DesignParameters);
  } else if ((predefinedType === "PARABOLICARC")) {
    result = _mapParabolicArc(file, segment.DesignParameters);
  } else if ((predefinedType === "CIRCULARARC")) {
    result = _mapCircularArc(file, segment.DesignParameters);
  } else if ((predefinedType === "CLOTHOID")) {
    result = _mapClothoid(file, segment.DesignParameters);
  } else {
    throw new Error(`Unexpected predefined type - got ${segment.DesignParameters.PredefinedType}`);
  }
  return result;
}
