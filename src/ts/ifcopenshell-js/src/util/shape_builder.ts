// Transpiled from src/ifcopenshell-python/ifcopenshell/util/shape_builder.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as tupleKeys from "../helpers/collections.js";
import * as derived from "../helpers/derived.js";
import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_element from "../util/element.js";
import * as util_placement from "../util/placement.js";
import * as util_representation from "../util/representation.js";
import * as util_unit from "../util/unit.js";

export const PRECISION: any = 1e-05;

export const [NP_X, NP_Y, NP_Z]: any[] = [0, 1, 2];

export const NP_XY: any = `:${2}`;

export const NP_XZ: any = [0, 2];

export const NP_YZ: any = [1, 2];

export const NP_YX: any = [1, 0];

export type VectorType = Array<number> | any | np.NDArray;

export type SequenceOfVectors = Array<VectorType> | np.NDArray;

export type VectorArray = np.NDArray;

export type MatrixArray = np.NDArray;

export function V(...args: any[]): any {
  if (((typeof args[0] === "number" && !Number.isInteger(args[0])) || (typeof args[0] === "number" && Number.isInteger(args[0])))) {
    return ndarray.array(args, "float64");
  }
  if (!((args.length === 1))) throw new Error("Only single argument is supported if providing a vector or a sequence of them.");
  return ndarray.array(args[0], "float64");
}

export function ifcSafeVectorType(v: VectorType | SequenceOfVectors): any {
  return ndarray.array(v, "float64").tolist();
}

export function isX(value: number, x: number, options: { siConversion?: number | null; } = {}): boolean {
  let { siConversion = null, } = options;
  if ((siConversion != null)) {
    value = (value * siConversion);
  }
  return ((x + PRECISION) > value && value > (x - PRECISION));
}

export function roundToPrecision(x: number, siConversion: number): number {
  return ((Math.round((x * siConversion) * 10 ** 5) / 10 ** 5) / siConversion);
}

export function npRoundToPrecision(v: VectorArray, siConversion: number): VectorArray {
  return np.divide(np.round(np.multiply(v, siConversion), 5), siConversion);
}

export function npNormalized(v: VectorType): VectorArray {
  return np.divide(np.asarray(v), (np.linalg.norm(np.asarray(v)) as number));
}

export function npMatrixNormalized(matrix: MatrixArray): MatrixArray {
  const scaleFactors = (np.linalg.norm(matrix.slice(":3", ":3"), undefined, 0) as np.NDArray);
  const rotationMatrix = matrix.copy();
  ((view: any) => np.copyto(view, np.divide(view, scaleFactors)))(rotationMatrix.slice(":3", ":3"));
  return rotationMatrix;
}

export function npLerp(a: VectorType, b: VectorType, t: number): VectorArray {
  return np.add(np.asarray(a), np.multiply(np.subtract(np.asarray(b), np.asarray(a)), t));
}

export function npTo3d(v: VectorType, options: { z?: number; } = {}): VectorArray {
  let { z = 0.0, } = options;
  const l = np.asarray(v).shape[0];
  if ((l === 2)) {
    return np.append(np.asarray(v), z);
  } else if ((l === 4)) {
    return np.asarray(v).slice(":3");
  }
  if (!(false)) throw new Error(`Unexpected vector length: ${l} (${v}).`);
  return null;
}

export function npTo4d(v: VectorType, options: { z?: number; w?: number; } = {}): VectorArray {
  let { z = 0.0, w = 1.0, } = options;
  const l = np.asarray(v).shape[0];
  if ((l === 2)) {
    return np.append(np.asarray(v), np.asarray([z, w]));
  } else if ((l === 3)) {
    return np.append(np.asarray(v), w);
  }
  if (!(false)) throw new Error(`Unexpected vector length: ${l} (${v}).`);
  return null;
}

export function npTo4x4(matrix3x3: MatrixArray): MatrixArray {
  const matrix4x4 = np.pad(matrix3x3, [[0, 1], [0, 1]]);
  matrix4x4.set([3, 3], 1);
  return matrix4x4;
}

export function npApplyMatrix(vectors: SequenceOfVectors, matrix: MatrixArray): MatrixArray {
  const m3x3 = matrix.slice(":3", ":3");
  const translation = matrix.slice(":3", "3");
  return np.add(np.matmul(np.stack(Array.from<any, any>(vectors, (row: any) => np.asarray(row))), m3x3.T), translation);
}

export function npAngle(a: VectorType, b: VectorType): number {
  return Math.acos(((np.dot(np.asarray(a), np.asarray(b)) as number) / ((np.linalg.norm(np.asarray(a)) as number) * (np.linalg.norm(np.asarray(b)) as number))));
}

export function npAngleSigned(a: VectorType, b: VectorType): number {
  if (!(((np.asarray(a).shape[0] === 2) && (np.asarray(b).shape[0] === 2)))) throw new Error("Only 2D vectors are supported.");
  const det = (((np.asarray(a).get([1]) as number) * (np.asarray(b).get([0]) as number)) - ((np.asarray(a).get([0]) as number) * (np.asarray(b).get([1]) as number)));
  const dot = (np.dot(np.asarray(a), np.asarray(b)) as number);
  return Math.atan2(det, dot);
}

export function npTranslationMatrix(vector: VectorType): MatrixArray {
  const eye = (np.eye(4) as np.NDArray);
  const M_TRANSLATION = [`${0}:${3}`, 3];
  np.copyto(eye.slice(`${0}:${3}`, "3"), np.asarray(vector));
  return eye;
}

export function npRotationMatrix(angle: number, size: number, options: { axis?: any; } = {}): MatrixArray {
  let { axis = null, } = options;
  let cosTheta: any, matrix: any, sinTheta: any;
  if (!((2 <= size && size <= 4))) {
    throw new Error(`Size must be [2;4], got ${size}.`);
  }
  cosTheta = Math.cos(angle);
  sinTheta = Math.sin(angle);
  if ((size === 2)) {
    return np.asarray([[cosTheta, (-sinTheta)], [sinTheta, cosTheta]]);
  }
  if (!((axis != null))) throw new Error("For non-2D matrices 'axis' argument is not optional.");
  if ((typeof axis === "string")) {
    if ((axis === "X")) {
      matrix = np.asarray([[1, 0, 0], [0, cosTheta, (-sinTheta)], [0, sinTheta, cosTheta]]);
    } else if ((axis === "Y")) {
      matrix = np.asarray([[cosTheta, 0, sinTheta], [0, 1, 0], [(-sinTheta), 0, cosTheta]]);
    } else if ((axis === "Z")) {
      matrix = np.asarray([[cosTheta, (-sinTheta), 0], [sinTheta, cosTheta, 0], [0, 0, 1]]);
    } else {
      if (!(false)) throw new Error(axis);
    }
  } else {
    axis = np.divide(np.asarray(axis), (np.linalg.norm(np.asarray(axis)) as number));
    const K = ndarray.asarray([[0, (-axis[2]), axis[1]], [axis[2], 0, (-axis[0])], [(-axis[1]), axis[0], 0]]);
    matrix = np.add(np.add(np.multiply(np.asarray(cosTheta), (np.eye(3) as np.NDArray)), np.multiply(np.asarray((1 - cosTheta)), np.outer(ndarray.asarray(axis), ndarray.asarray(axis)))), np.multiply(np.asarray(sinTheta), K));
  }
  if ((size === 4)) {
    return npTo4x4(matrix);
  }
  return matrix;
}

export function npMatrixToEuler(matrix: any): [number, number, number] {
  if ((!((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(matrix.shape, [3, 3]) && !((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(matrix.shape, [4, 4]))) {
    throw new Error(`Matrix must be 3x3 or 4x4, got ${matrix.shape}.`);
  }
  matrix = npMatrixNormalized(matrix);
  const y = (-Math.asin((matrix.get([2, 0]) as number)));
  const cosY = Math.cos(y);
  const x = Math.atan2(((matrix.get([2, 1]) as number) / cosY), ((matrix.get([2, 2]) as number) / cosY));
  const z = Math.atan2(((matrix.get([1, 0]) as number) / cosY), ((matrix.get([0, 0]) as number) / cosY));
  return [x, y, z];
}

export function npNormal(vectors: SequenceOfVectors): VectorArray {
  let v0: any, v1: any, v2: any;
  if (!((np.stack(Array.from<any, any>(vectors, (row: any) => np.asarray(row))).shape[0] === 3))) throw new Error("3 vectors required");
  const vertsNp = np.stack(Array.from<any, any>(np.stack(Array.from<any, any>(vectors, (row: any) => np.asarray(row))).slice(":3"), (row: any) => np.asarray(row)));
  [v0, v1, v2] = [...(vertsNp.slice(":3") as Iterable<np.NDArray>)];
  const edge1 = np.subtract(v1, v0);
  const edge2 = np.subtract(v2, v0);
  const normal = np.cross(edge1, edge2);
  const norm = (np.linalg.norm(normal) as number);
  return np.divide(normal, norm);
}

export function npIntersectLineLine(v1: VectorType, v2: VectorType, v3: VectorType, v4: VectorType): [np.NDArray, np.NDArray] {
  let crossD1D2Norm: any;
  const d1 = np.subtract(np.asarray(v2), np.asarray(v1));
  const d2 = np.subtract(np.asarray(v4), np.asarray(v3));
  const crossD1D2 = np.cross(d1, d2);
  crossD1D2Norm = (np.linalg.norm(crossD1D2) as number);
  if (isX(crossD1D2Norm, 0)) {
    throw new Error("Lines are parallel and do not intersect uniquely.");
  }
  const r = np.subtract(np.asarray(v3), np.asarray(v1));
  const t = ((np.dot(np.cross(r, d2), crossD1D2) as number) / (crossD1D2Norm ** 2));
  const u = ((np.dot(np.cross(r, d1), crossD1D2) as number) / (crossD1D2Norm ** 2));
  const pointOnLine1 = np.add(np.asarray(v1), np.multiply(np.asarray(t), d1));
  const pointOnLine2 = np.add(np.asarray(v3), np.multiply(np.asarray(u), d2));
  return [pointOnLine1, pointOnLine2];
}

export function intersectXAxis2d(p1: VectorType, p2: VectorType, options: { y?: number; } = {}): number | null {
  let { y = 0, } = options;
  let x1: any, x2: any, y1: any, y2: any;
  [x1, y1] = [Number((np.asarray(p1).get([0]) as number)), Number((np.asarray(p1).get([1]) as number))];
  [x2, y2] = [Number((np.asarray(p2).get([0]) as number)), Number((np.asarray(p2).get([1]) as number))];
  if (isX(y1, y2)) {
    return null;
  }
  const t = ((y - y1) / (y2 - y1));
  return (x1 + (t * (x2 - x1)));
}

export function arcToPolylinePoints(start: VectorType, mid: VectorType, end: VectorType, options: { subdivisions?: number; } = {}): Array<Array<number>> {
  let { subdivisions = 16, } = options;
  let ex: any, ey: any, i: any, mx: any, my: any, pts: any, sx: any, sy: any;
  if ((subdivisions < 1)) {
    throw new Error(`subdivisions must be >= 1, got ${subdivisions}`);
  }
  if ((np.asarray(start).shape[0] >= 3)) {
    const zTol = 1e-09;
    if (!((((a: number, b: number, o: { relTol?: number; absTol?: number } = {}) => Math.abs(a - b) <= Math.max((o.relTol ?? 1e-9) * Math.max(Math.abs(a), Math.abs(b)), o.absTol ?? 0))((np.asarray(start).get([2]) as number), (np.asarray(mid).get([2]) as number), { absTol: zTol }) && ((a: number, b: number, o: { relTol?: number; absTol?: number } = {}) => Math.abs(a - b) <= Math.max((o.relTol ?? 1e-9) * Math.max(Math.abs(a), Math.abs(b)), o.absTol ?? 0))((np.asarray(start).get([2]) as number), (np.asarray(end).get([2]) as number), { absTol: zTol })))) {
      throw new Error(`arc_to_polyline_points only handles arcs in the XY plane; got mismatched Z coordinates (${(np.asarray(start).get([2]) as number)}, ${(np.asarray(mid).get([2]) as number)}, ${(np.asarray(end).get([2]) as number)}).`);
    }
  }
  sx = (np.asarray(start).get([0]) as number);
  sy = (np.asarray(start).get([1]) as number);
  mx = (np.asarray(mid).get([0]) as number);
  my = (np.asarray(mid).get([1]) as number);
  ex = (np.asarray(end).get([0]) as number);
  ey = (np.asarray(end).get([1]) as number);
  const d = (2 * (((sx * (my - ey)) + (mx * (ey - sy))) + (ex * (sy - my))));
  if ((Math.abs(d) < 1e-12)) {
    return [(Array.from<any>(start) as any), (Array.from<any>(end) as any)];
  }
  const cx = ((((((sx ** 2) + (sy ** 2)) * (my - ey)) + (((mx ** 2) + (my ** 2)) * (ey - sy))) + (((ex ** 2) + (ey ** 2)) * (sy - my))) / d);
  const cy = ((((((sx ** 2) + (sy ** 2)) * (ex - mx)) + (((mx ** 2) + (my ** 2)) * (sx - ex))) + (((ex ** 2) + (ey ** 2)) * (mx - sx))) / d);
  const aStart = Math.atan2((sy - cy), (sx - cx));
  const aMid = Math.atan2((my - cy), (mx - cx));
  const aEnd = Math.atan2((ey - cy), (ex - cx));
  const sweep = _signedSweepThroughMid(aStart, aMid, aEnd);
  const radius = Math.hypot((sx - cx), (sy - cy));
  pts = [];
  for (i = 0; i < (subdivisions + 1); i++) {
    const t = (i / subdivisions);
    const angle = (aStart + (sweep * t));
    const x = (cx + (radius * Math.cos(angle)));
    const y = (cy + (radius * Math.sin(angle)));
    if ((np.asarray(start).shape[0] === 2)) {
      pts.push([x, y]);
    } else {
      pts.push([x, y, (np.asarray(start).get([2]) as number)]);
    }
  }
  return pts;
}

export function _signedSweepThroughMid(aStart: number, aMid: number, aEnd: number): number {
  const twoPi = (2 * Math.PI);
  const ccwTotal = ((aEnd - aStart) % twoPi);
  const ccwToMid = ((aMid - aStart) % twoPi);
  if ((ccwToMid <= ccwTotal)) {
    return ccwTotal;
  }
  return (-((aStart - aEnd) % twoPi));
}

export function polygonalFaceSetToFacetedBrep(faceSet: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let ifcFaces: any, index: any, out: any;
  if (!((faceSet.isA("IfcPolygonalFaceSet") || faceSet.isA("IfcTriangulatedFaceSet")))) {
    throw new Error(`polygonal_face_set_to_faceted_brep expected IfcPolygonalFaceSet or IfcTriangulatedFaceSet, got ${faceSet.isA()}.`);
  }
  if ((faceSet.Coordinates == null)) {
    throw new Error(`${faceSet.isA()} #${faceSet.id()} has no Coordinates point list.`);
  }
  const ifcFile = faceSet.file();
  const coords = faceSet.Coordinates.CoordList;
  const vertexCount = coords.length;
  const ifcPoints = coords.map((c: any) => (ifcFile.create("IfcCartesianPoint", [(Array.from<any>((c as Iterable<number>)) as any)])));
  function _resolve(indices: Array<number>): Array<ifcopenshell.EntityInstance> {
    const out = [];
    for (const index of indices) {
      if (!((1 <= index && index <= vertexCount))) {
        throw new Error(`${faceSet.isA()} #${faceSet.id()} face references vertex ${index}, outside CoordList range 1..${vertexCount}.`);
      }
      out.push(ifcPoints[(index - 1)]);
    }
    return out;
  }

  ifcFaces = [];
  if (faceSet.isA("IfcTriangulatedFaceSet")) {
    for (const triangle of faceSet.CoordIndex) {
      const loop = ifcFile.create("IfcPolyLoop", [_resolve(triangle)]);
      ifcFaces.push(ifcFile.create("IfcFace", [[ifcFile.create("IfcFaceOuterBound", [loop, true])]]));
    }
  } else {
    for (const indexedFace of faceSet.Faces) {
      const outerLoop = ifcFile.create("IfcPolyLoop", [_resolve(indexedFace.CoordIndex)]);
      const bounds = [ifcFile.create("IfcFaceOuterBound", [outerLoop, true])];
      if (indexedFace.isA("IfcIndexedPolygonalFaceWithVoids")) {
        for (const inner of (indexedFace.InnerCoordIndices ?? [])) {
          bounds.push(ifcFile.create("IfcFaceBound", [ifcFile.create("IfcPolyLoop", [_resolve(inner)]), true]));
        }
      }
      ifcFaces.push(ifcFile.create("IfcFace", [bounds]));
    }
  }
  return ifcFile.create("IfcFacetedBrep", [ifcFile.create("IfcClosedShell", [ifcFaces])]);
}

export class ShapeBuilder {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  constructor(ifcFile: ifcopenshell.File) {
    this.file = ifcFile;
  }

  polyline(points: any, options: { closed?: boolean; positionOffset?: VectorType | null; arcPoints?: Array<number>; } = {}): ifcopenshell.EntityInstance {
    let { closed = false, positionOffset = null, arcPoints = [], } = options;
    let coords: any, ifcCurve: any, ifcPoints: any;
    if ((arcPoints.length > 0 && (this.file.schema() === "IFC2X3"))) {
      throw new Error("Arcs are not supported for IFC2X3.");
    }
    coords = np.stack(Array.from<any, any>(points, (row: any) => np.asarray(row)));
    if ((positionOffset != null)) {
      coords = np.add(coords, np.asarray(positionOffset));
    }
    if ((this.file.schema() === "IFC2X3")) {
      ifcPoints = coords.tolist().map((p: any) => (this.file.create("IfcCartesianPoint", [p])));
      if (closed) {
        ifcPoints.push(ifcPoints[0]);
      }
      ifcCurve = this.file.create("IfcPolyline", { Points: ifcPoints });
      return ifcCurve;
    }
    const dimensions = coords.slice("0").shape[0];
    if ((dimensions === 2)) {
      ifcPoints = this.file.create("IfcCartesianPointList2D", [coords.tolist()]);
    } else if ((dimensions === 3)) {
      ifcPoints = this.file.create("IfcCartesianPointList3D", [coords.tolist()]);
    } else {
      throw new Error(`Point has unexpected number of dimensions - ${dimensions}.`);
    }
    if ((!(closed) && !(arcPoints.length > 0))) {
      ifcCurve = this.file.create("IfcIndexedPolyCurve", { Points: ifcPoints });
      return ifcCurve;
    }
    const segments = [];
    let curI = 0;
    let closedByArc = false;
    while ((curI < (coords.shape[0] - 1))) {
      const curIIfc = (curI + 1);
      if (arcPoints.includes((curI + 1))) {
        if (((curIIfc + 1) < coords.shape[0])) {
          segments.push([curIIfc, (curIIfc + 1), (curIIfc + 2)]);
        } else {
          segments.push([curIIfc, (curIIfc + 1), 1]);
          closedByArc = true;
        }
        curI += 2;
      } else {
        segments.push([curIIfc, (curIIfc + 1)]);
        curI += 1;
      }
    }
    if ((closed && !(closedByArc))) {
      segments.push([coords.shape[0], 1]);
    }
    const ifcSegments = [];
    let currentLineSegment = [];
    const lastSegment = (segments.length - 1);
    for (const [segI, segment] of Array.from<any>(segments).entries()) {
      if ((segment.length === 2)) {
        currentLineSegment.push(...(!(currentLineSegment?.length > 0) ? segment : segment.slice(1)));
      }
      if ((currentLineSegment.length > 0 && ((segment.length === 3) || (segI === lastSegment)))) {
        ifcSegments.push(this.file.create("IfcLineIndex", [currentLineSegment]));
        currentLineSegment = [];
      }
      if ((segment.length === 3)) {
        ifcSegments.push(this.file.create("IfcArcIndex", [segment]));
      }
    }
    ifcCurve = this.file.create("IfcIndexedPolyCurve", { Points: ifcPoints, Segments: ifcSegments });
    return ifcCurve;
  }

  static getRectangleCoords(options: { size?: VectorType; position?: VectorType | null; } = {}): MatrixArray {
    let { size = [1.0, 1.0], position = null, } = options;
    let points: any;
    const sizeNp = np.asarray(size);
    if ((position == null)) {
      const dimensions = sizeNp.shape[0];
      points = (np.full([4, dimensions], 0.0) as np.NDArray);
    } else {
      points = np.tile(np.asarray(position), [4, 1]);
    }
    const nonEmptyCoords = np.nonzero(sizeNp)[0];
    points.set([1, (nonEmptyCoords.get([0]) as number)], (points.get([1, (nonEmptyCoords.get([0]) as number)]) as number) + (sizeNp.get([(nonEmptyCoords.get([0]) as number)]) as number));
    ((view: any) => np.copyto(view, np.add(view, sizeNp)))(points.slice("2"));
    points.set([3, (nonEmptyCoords.get([1]) as number)], (points.get([3, (nonEmptyCoords.get([1]) as number)]) as number) + (sizeNp.get([(nonEmptyCoords.get([1]) as number)]) as number));
    return points;
  }

  rectangle(options: { size?: VectorType; position?: VectorType | null; } = {}): ifcopenshell.EntityInstance {
    let { size = [1.0, 1.0], position = null, } = options;
    return this.polyline(ShapeBuilder.getRectangleCoords({ size, position }), { closed: true });
  }

  circle(options: { center?: VectorType; radius?: number; } = {}): ifcopenshell.EntityInstance {
    let { center = [0.0, 0.0], radius = 1.0, } = options;
    const ifcCenter = this.createAxis2Placement2d({ position: center });
    const ifcCurve = this.file.create("IfcCircle", [ifcCenter, radius]);
    return ifcCurve;
  }

  plane(options: { location?: VectorType; normal?: VectorType; } = {}): ifcopenshell.EntityInstance {
    let { location = [0.0, 0.0, 0.0], normal = [0.0, 0.0, 1.0], } = options;
    let arbitraryVector: any;
    if (np.allclose(np.round(np.asarray(normal), 2), np.asarray([0.0, 0.0, 1.0]))) {
      arbitraryVector = [0.0, 1.0, 0.0];
    } else {
      arbitraryVector = [0.0, 0.0, 1.0];
    }
    const xAxis = npNormalized(np.cross(np.asarray(normal), np.asarray(arbitraryVector)));
    const axisPlacement = this.createAxis2Placement3d({ position: location, zAxis: normal, xAxis });
    return this.file.create("IfcPlane", [axisPlacement]);
  }

  curveBetweenTwoPoints(points: any): ifcopenshell.EntityInstance {
    let diff: any;
    diff = np.subtract(np.asarray(points[1]), np.asarray(points[0]));
    const maxDiffI = (np.argmax(np.abs(diff)) as number);
    const diffSign = (np.zeros_like(diff) as np.NDArray);
    diffSign.set([maxDiffI], Math.sign((diff.get([maxDiffI]) as number)));
    diff = np.multiply(np.asarray([0.01, 0.01]), diffSign);
    const middlePoint = np.add(np.asarray(points[0]), diff);
    points = [points[0], middlePoint, points[1]];
    points = points.map((p: any) => (ifcSafeVectorType(p)));
    const seg = this.file.create("IfcArcIndex", [[1, 2, 3]]);
    const ifcPoints = this.file.create("IfcCartesianPointList2D", [points]);
    const curve = this.file.create("IfcIndexedPolyCurve", { Points: ifcPoints, Segments: [seg] });
    return curve;
  }

  getTrimPointsFromMask(xAxisRadius: number, yAxisRadius: number, trimPointsMask: Array<number>, options: { positionOffset?: VectorType | null; } = {}): np.NDArray {
    let { positionOffset = null, } = options;
    const points = np.asarray([[xAxisRadius, 0], [0, yAxisRadius], [(-xAxisRadius), 0], [0, (-yAxisRadius)]]);
    const trimPoints = points.iindex(np.asarray(Array.from<any>(trimPointsMask)));
    if ((positionOffset == null)) {
      return trimPoints;
    }
    return np.add(trimPoints, np.asarray(positionOffset));
  }

  createEllipseCurve(xAxisRadius: number, yAxisRadius: number, options: { position?: VectorType; trimPoints?: any; refXDirection?: VectorType; trimPointsMask?: Array<number>; } = {}): ifcopenshell.EntityInstance {
    let { position = [0.0, 0.0], trimPoints = [], refXDirection = [1.0, 0.0], trimPointsMask = [], } = options;
    const ifcPosition = this.createAxis2Placement2d({ position, xDirection: refXDirection });
    const ifcEllipse = this.file.create("IfcEllipse", { Position: ifcPosition, SemiAxis1: xAxisRadius, SemiAxis2: yAxisRadius });
    if (!(trimPoints.length > 0)) {
      if (!(trimPointsMask.length > 0)) {
        return ifcEllipse;
      }
      trimPoints = this.getTrimPointsFromMask(xAxisRadius, yAxisRadius, trimPointsMask, { positionOffset: position });
    }
    const trim1 = [this.file.create("IfcCartesianPoint", [ifcSafeVectorType(np.stack(Array.from<any, any>(trimPoints, (row: any) => np.asarray(row))).slice("0"))])];
    const trim2 = [this.file.create("IfcCartesianPoint", [ifcSafeVectorType(np.stack(Array.from<any, any>(trimPoints, (row: any) => np.asarray(row))).slice("1"))])];
    const trimEllipse = this.file.create("IfcTrimmedCurve", { BasisCurve: ifcEllipse, Trim1: trim1, Trim2: trim2, SenseAgreement: true, MasterRepresentation: "CARTESIAN" });
    return trimEllipse;
  }

  profile(outerCurve: ifcopenshell.EntityInstance, options: { name?: string; innerCurves?: any; profileType?: string; } = {}): ifcopenshell.EntityInstance {
    let { name = null, innerCurves = [], profileType = "AREA", } = options;
    let profile: any;
    if ((derived.dim(outerCurve) !== 2)) {
      throw new Error(`Outer curve for IfcArbitraryClosedProfileDef/IfcIfcArbitraryProfileDefWithVoid should be 2D to be valid, currently it has ${derived.dim(outerCurve)} dimensions.
      Ref: https://ifc43-docs.standards.buildingsmart.org/IFC/RELEASE/IFC4x3/HTML/lexical/IfcArbitraryClosedProfileDef.htm#8.15.3.1.4-Formal-propositions`);
    }
    const kwargs: any = ({ "ProfileName": name, "ProfileType": profileType, "OuterCurve": outerCurve });
    if (innerCurves.length > 0) {
      if (!(((innerCurves != null && typeof Object(innerCurves)[Symbol.iterator] === "function" && !(innerCurves instanceof ifcopenshell.EntityInstance))))) {
        innerCurves = [innerCurves];
        if (Array.from<any>(innerCurves).map((curve: any) => ((derived.dim(curve) !== 2))).some(Boolean)) {
          throw new Error("WARNING. InnerCurve for IfcIfcArbitraryProfileDefWithVoid sould be 2D to be valid, currently on one of the inner curves is using different amount of dimensions.\nRef: https://ifc43-docs.standards.buildingsmart.org/IFC/RELEASE/IFC4x3/HTML/lexical/IfcArbitraryClosedProfileDef.htm#8.15.3.1.4-Formal-propositions");
        }
      }
      profile = this.file.create("IfcArbitraryProfileDefWithVoids", { InnerCurves: innerCurves, ...kwargs });
    } else {
      profile = this.file.create("IfcArbitraryClosedProfileDef", { ...kwargs });
    }
    return profile;
  }

  translate(curveOrItem: any, translation: VectorType, options: { createCopy?: boolean; } = {}): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> {
    let { createCopy = false, } = options;
    let basePosition: any, processedObjects: any;
    const multipleObjects = ((curveOrItem != null && typeof Object(curveOrItem)[Symbol.iterator] === "function" && !(curveOrItem instanceof ifcopenshell.EntityInstance)));
    if (!(multipleObjects)) {
      curveOrItem = [curveOrItem];
    }
    processedObjects = [];
    for (let c of curveOrItem) {
      if (createCopy) {
        c = util_element.copyDeep(this.file, c);
      }
      if (["IfcIndexedPolyCurve", "IfcPolyline"].includes(c.isA())) {
        let coords = this.getPolylineCoords(c);
        coords = np.add(coords, np.asarray(translation));
        this.setPolylineCoords(c, coords);
      } else if ((c.isA("IfcCircle") || c.isA("IfcExtrudedAreaSolid") || c.isA("IfcEllipse"))) {
        basePosition = ndarray.asarray(c.Position.Location.Coordinates);
        c.Position.Location.Coordinates = ifcSafeVectorType(np.add(basePosition, np.asarray(translation)));
      } else if (c.isA("IfcTessellatedFaceSet")) {
        c.Coordinates.CoordList = ifcSafeVectorType(np.add(np.stack(Array.from<any, any>(c.Coordinates.CoordList, (row: any) => np.asarray(row))), np.asarray(translation)));
      } else if (c.isA("IfcShapeRepresentation")) {
        for (const item of c.Items) {
          this.translate(item, translation);
        }
      } else if (c.isA("IfcTrimmedCurve")) {
        basePosition = np.asarray(c.Trim1[0].Coordinates);
        c.Trim1[0].Coordinates = ifcSafeVectorType(np.add(basePosition, np.asarray(translation)));
        basePosition = np.asarray(c.Trim2[0].Coordinates);
        c.Trim2[0].Coordinates = ifcSafeVectorType(np.add(basePosition, np.asarray(translation)));
        this.translate(c.BasisCurve, translation);
      } else {
        throw new Error(`${c} is not supported for translate() method.`);
      }
      processedObjects.push(c);
    }
    return (multipleObjects ? processedObjects : processedObjects[0]);
  }

  rotate2dPoint(point2d: VectorType, options: { angle?: number; pivotPoint?: VectorType; counterClockwise?: boolean; } = {}): np.NDArray {
    let { angle = 90.0, pivotPoint = [0.0, 0.0], counterClockwise = false, } = options;
    let pivot: any, relativePoint: any;
    const angleRad = (((v: number) => v * Math.PI / 180)(angle) * (counterClockwise ? 1 : (-1)));
    pivot = np.asarray(pivotPoint);
    relativePoint = np.subtract(np.asarray(point2d), pivot);
    relativePoint = np.matmul(npRotationMatrix(angleRad, 2), relativePoint);
    const finalPoint = np.add(relativePoint, pivot);
    return finalPoint;
  }

  rotate(curveOrItem: any, options: { angle?: number; pivotPoint?: VectorType; counterClockwise?: boolean; createCopy?: boolean; } = {}): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> {
    let { angle = 90.0, pivotPoint = [0.0, 0.0], counterClockwise = false, createCopy = false, } = options;
    let basePosition: any, newPosition: any, processedObjects: any;
    const multipleObjects = ((curveOrItem != null && typeof Object(curveOrItem)[Symbol.iterator] === "function" && !(curveOrItem instanceof ifcopenshell.EntityInstance)));
    if (!(multipleObjects)) {
      curveOrItem = [curveOrItem];
    }
    processedObjects = [];
    for (let c of curveOrItem) {
      if (createCopy) {
        c = util_element.copyDeep(this.file, c);
      }
      if (["IfcIndexedPolyCurve", "IfcPolyline"].includes(c.isA())) {
        const originalCoords = this.getPolylineCoords(c);
        const coords = Array.from<any>(originalCoords).map((co: any) => (this.rotate2dPoint(co, { angle, pivotPoint, counterClockwise })));
        this.setPolylineCoords(c, coords);
      } else if (c.isA("IfcCircle")) {
        basePosition = c.Position.Location.Coordinates;
        newPosition = this.rotate2dPoint(basePosition, { angle, pivotPoint, counterClockwise });
        c.Position.Location.Coordinates = ifcSafeVectorType(newPosition);
      } else if (c.isA("IfcExtrudedAreaSolid")) {
        basePosition = c.Position.Location.Coordinates;
        newPosition = this.rotate2dPoint(basePosition.slice(0, 2), { angle, pivotPoint, counterClockwise });
        newPosition = npTo3d(newPosition);
        newPosition.set([2], basePosition[2]);
        c.Position.Location.Coordinates = ifcSafeVectorType(newPosition);
        this.rotate(c.SweptArea.OuterCurve, { angle, pivotPoint, counterClockwise });
      } else {
        throw new Error(`${c} is not supported for rotate() method.`);
      }
      processedObjects.push(c);
    }
    return (multipleObjects ? processedObjects : processedObjects[0]);
  }

  mirror2dPoint(point2d: VectorType, options: { mirrorAxes?: VectorType; mirrorPoint?: VectorType; } = {}): np.NDArray {
    let { mirrorAxes = [1.0, 1.0], mirrorPoint = [0.0, 0.0], } = options;
    let axesFactors: any, origin: any, relativePoint: any;
    axesFactors = np.where(np.greater(np.asarray(mirrorAxes), 0), (-1), 1);
    origin = np.asarray(mirrorPoint);
    relativePoint = np.subtract(np.asarray(point2d), origin);
    relativePoint = np.multiply(relativePoint, axesFactors);
    const point2dRes = np.add(relativePoint, origin);
    return point2dRes;
  }

  createAxis2Placement3d(options: { position?: VectorType; zAxis?: VectorType; xAxis?: VectorType; } = {}): ifcopenshell.EntityInstance {
    let { position = [0.0, 0.0, 0.0], zAxis = [0.0, 0.0, 1.0], xAxis = [1.0, 0.0, 0.0], } = options;
    return this.file.create("IfcAxis2Placement3D", { ...[this.file.create("IfcCartesianPoint", [ifcSafeVectorType(position)])], Axis: this.file.create("IfcDirection", [ifcSafeVectorType(zAxis)]), RefDirection: this.file.create("IfcDirection", [ifcSafeVectorType(xAxis)]) });
  }

  createAxis2Placement3dFromMatrix(options: { matrix?: any; } = {}): ifcopenshell.EntityInstance {
    let { matrix = null, } = options;
    if ((matrix == null)) {
      matrix = (np.eye(4) as np.NDArray);
    }
    return this.createAxis2Placement3d({ position: matrix.slice(":3", "3"), zAxis: matrix.slice(":3", "2"), xAxis: matrix.slice(":3", "0") });
  }

  createAxis2Placement2d(options: { position?: VectorType; xDirection?: VectorType | null; } = {}): ifcopenshell.EntityInstance {
    let { position = [0.0, 0.0], xDirection = null, } = options;
    const refDirection = (xDirection?.length > 0 ? this.file.create("IfcDirection", [ifcSafeVectorType(xDirection)]) : null);
    return this.file.create("IfcAxis2Placement2D", { Location: this.file.create("IfcCartesianPoint", [ifcSafeVectorType(position)]), RefDirection: refDirection });
  }

  vertex(options: { position?: VectorType; } = {}): ifcopenshell.EntityInstance {
    let { position = [0.0, 0.0, 0.0], } = options;
    return this.file.create("IfcVertexPoint", [this.file.create("IfcCartesianPoint", [ifcSafeVectorType(position)])]);
  }

  edge(options: { start?: VectorType; end?: VectorType; } = {}): ifcopenshell.EntityInstance {
    let { start = [0.0, 0.0, 0.0], end = [1.0, 0.0, 0.0], } = options;
    return this.file.create("IfcEdge", [this.vertex({ position: start }), this.vertex({ position: end })]);
  }

  face(points: any, options: { innerBounds?: Array<SequenceOfVectors>; } = {}): ifcopenshell.EntityInstance {
    let { innerBounds = [], } = options;
    let bounds = [this.file.create("IfcFaceOuterBound", [this.polyloop(points), true])];
    bounds.push(...innerBounds.map((p: any) => (this.file.create("IfcFaceBound", [this.polyloop(p), true]))));
    return this.file.create("IfcFace", [bounds]);
  }

  polyloop(points: any): ifcopenshell.EntityInstance {
    return this.file.create("IfcPolyLoop", [Array.from<any>(ifcSafeVectorType(points)).map((p: any) => (this.file.create("IfcCartesianPoint", [p])))]);
  }

  faceSurface(points: any, options: { innerBounds?: Array<SequenceOfVectors>; normal?: VectorType | null; xAxis?: VectorType | null; } = {}): ifcopenshell.EntityInstance {
    let { innerBounds = [], normal = null, xAxis = null, } = options;
    let coordinates = ndarray.array(points, "float64");
    let holes = innerBounds.map((p: any) => (ndarray.array(p, "float64")));
    if (((coordinates.shape[0] < 3) || Array.from<any>(holes).map((h: any) => ((h.shape[0] < 3))).some(Boolean))) {
      throw new Error("A face and each of its holes need at least 3 points");
    }
    let planeNormal = ShapeBuilder.getPolygonNormal(coordinates);
    if (((normal != null) && ((np.dot(planeNormal, (np.array(normal, "float64") as np.NDArray)) as number) < 0.0))) {
      coordinates = coordinates.slice("::-1");
      holes = holes.map((h: any) => (h.slice("::-1")));
      planeNormal = np.negative(planeNormal);
    }
    const everything = np.vstack([coordinates, ...Array.from<any, any>(holes, (v: any) => np.asarray(v))]);
    const size = ((np.ptp(everything, 0) as np.NDArray).max() as number);
    if (((np.abs(np.matmul(np.subtract(everything, coordinates.slice("0")), planeNormal)).max() as number) > (1e-05 * size))) {
      throw new Error("The points of a face must lie in one plane");
    }
    let xDirection = null;
    if ((xAxis != null)) {
      xDirection = (np.array(xAxis, "float64") as np.NDArray);
      xDirection = np.subtract(xDirection, np.multiply(np.asarray((np.dot(xDirection, planeNormal) as number)), planeNormal));
      if (((np.linalg.norm(ndarray.asarray(xDirection)) as number) < (1e-06 * (np.linalg.norm(np.asarray(xAxis)) as number)))) {
        xDirection = null;
      }
    }
    if ((xDirection == null)) {
      xDirection = np.subtract(coordinates.slice("1"), coordinates.slice("0"));
      xDirection = np.subtract(ndarray.asarray(xDirection), np.multiply(np.asarray((np.dot(ndarray.asarray(xDirection), planeNormal) as number)), planeNormal));
    }
    xDirection = ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a / b : np.divide(np.asarray(a), b))(xDirection, (np.linalg.norm(ndarray.asarray(xDirection)) as number));
    const plane = this.file.create("IfcPlane", [this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [ifcSafeVectorType(coordinates.slice("0"))]), this.file.create("IfcDirection", [ifcSafeVectorType(planeNormal)]), this.file.create("IfcDirection", [ifcSafeVectorType(xDirection)])])]);
    let bounds = [this.file.create("IfcFaceOuterBound", [this.edgeLoop(coordinates), true])];
    bounds.push(...holes.map((h: any) => (this.file.create("IfcFaceBound", [this.edgeLoop(h), true]))));
    return this.file.create("IfcFaceSurface", [bounds, plane, true]);
  }

  edgeLoop(points: any): ifcopenshell.EntityInstance {
    const vertices = Array.from<any>((ndarray.array(points, "float64") as Iterable<np.NDArray>)).map((p: any) => (this.vertex({ position: p })));
    const edges = Array.from<any>(((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(vertices), Array.from<any>([...vertices.slice(1), ...vertices.slice(0, 1)]))).map(([start, end]: any) => (this.file.create("IfcOrientedEdge", [null, null, this.file.create("IfcEdge", [start, end]), true])));
    return this.file.create("IfcEdgeLoop", [edges]);
  }

  static getPolygonNormal(points: any): VectorArray {
    const coordinates = ndarray.array(points, "float64");
    const normal = (np.sum(np.cross(coordinates, np.roll(coordinates, (-1), 0)), 0) as np.NDArray);
    const length = (np.linalg.norm(normal) as number);
    if ((length === 0.0)) {
      throw new Error("The points of a face must not all lie on one line");
    }
    return np.divide(normal, length);
  }

  static getMeshBoundaries(vertices: any, faces: Array<Array<number>>): [Array<number>, Array<Array<number>>] {
    let edgeCount: any, end: any, face: any, following: any, loop: any, loops: any, points: any, start: any;
    if (!(faces.length > 0)) {
      throw new Error("A face needs at least one polygon");
    }
    edgeCount = new Map<any, any>();
    for (face of faces) {
      for ([start, end] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(face), Array.from<any>([...face.slice(1), ...face.slice(0, 1)]))) {
        const key = tupleKeys.frozenset([start, end]);
        edgeCount.set(key, ((edgeCount.has(key) ? edgeCount.get(key) : 0) + 1));
      }
    }
    following = new Map<any, any>();
    for (face of faces) {
      for ([start, end] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(face), Array.from<any>([...face.slice(1), ...face.slice(0, 1)]))) {
        if ((edgeCount.get(tupleKeys.frozenset([start, end])) !== 1)) {
          continue;
        }
        if (following.has(start)) {
          throw new Error("The boundaries of a face must not touch at a vertex");
        }
        following.set(start, end);
      }
    }
    loops = [];
    for (face of faces) {
      for (start of face) {
        if (!following.has(start)) {
          continue;
        }
        loop = [start];
        end = ((map: Map<any, any>, key: any) => { if (!map.has(key)) throw new Error("KeyError"); const value = map.has(key) ? map.get(key) : null; map.delete(key); return value; })(following, start);
        while ((end !== start)) {
          loop.push(end);
          if (!following.has(end)) {
            throw new Error("The boundaries of a face must be closed");
          }
          end = ((map: Map<any, any>, key: any) => { if (!map.has(key)) throw new Error("KeyError"); const value = map.has(key) ? map.get(key) : null; map.delete(key); return value; })(following, end);
        }
        loops.push(loop);
      }
    }
    const coordinates = ndarray.array(vertices, "float64");
    let normal = (np.zeros([3]) as np.NDArray);
    for (face of faces) {
      points = coordinates.iindex(np.asarray(Array.from<any>(face)));
      normal = np.add(normal, (np.sum(np.cross(points, np.roll(points, (-1), 0)), 0) as np.NDArray));
    }
    const areas = [];
    for (loop of loops) {
      points = coordinates.iindex(np.asarray(loop));
      areas.push((np.dot((np.sum(np.cross(points, np.roll(points, (-1), 0)), 0) as np.NDArray), normal) as number));
    }
    const outer = Array.from<any>(((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(loops), Array.from<any>(areas))).filter(([loop, area]: any) => (area > 0.0)).map(([loop, area]: any) => (loop));
    if ((outer.length !== 1)) {
      throw new Error(`A face has one outer boundary, not ${outer.length}`);
    }
    return [outer[0], Array.from<any>(((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(loops), Array.from<any>(areas))).filter(([loop, area]: any) => (area <= 0.0)).map(([loop, area]: any) => (loop))];
  }

  mirror(curveOrItem: any, options: { mirrorAxes?: any; mirrorPoint?: VectorType; createCopy?: boolean; placementMatrix?: np.NDArray | null; } = {}): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> {
    let { mirrorAxes = [1.0, 1.0], mirrorPoint = [0.0, 0.0], createCopy = false, placementMatrix = null, } = options;
    let basePosition: any, coBase: any, invertedPlacementMatrix: any, newPosition: any, npX: any, npY: any, npZ: any, processedObjects: any;
    const npXY = `:${2}`;
    [npX, npY, npZ] = [0, 1, 2];
    const multipleObjects = ((curveOrItem != null && typeof Object(curveOrItem)[Symbol.iterator] === "function" && !(curveOrItem instanceof ifcopenshell.EntityInstance)));
    curveOrItem = (!(multipleObjects) ? [curveOrItem] : curveOrItem);
    const multipleTransformations = !(((typeof (ndarray.asarray(mirrorAxes).get([0]) as number) === "number" && !Number.isInteger((ndarray.asarray(mirrorAxes).get([0]) as number))) || (typeof (ndarray.asarray(mirrorAxes).get([0]) as number) === "number" && Number.isInteger((ndarray.asarray(mirrorAxes).get([0]) as number)))));
    const mirrorAxesData = (!(multipleTransformations) ? [mirrorAxes] : mirrorAxes);
    processedObjects = [];
    for (const curveOrItemEl of curveOrItem) {
      for (mirrorAxes of mirrorAxesData) {
        const c = (createCopy ? util_element.copyDeep(this.file, curveOrItemEl) : curveOrItemEl);
        if (["IfcIndexedPolyCurve", "IfcPolyline"].includes(c.isA())) {
          const originalCoords = this.getPolylineCoords(c);
          invertedPlacementMatrix = ((placementMatrix != null) ? np.linalg.inv(np.ascontiguousarray(placementMatrix)) : null);
          const coords = [];
          for (let co of originalCoords) {
            coBase = ndarray.asarray(co);
            if ((placementMatrix != null)) {
              coBase = np.matmul(placementMatrix, npTo3d(coBase));
              co = this.mirror2dPoint(coBase.slice(npXY), { mirrorAxes, mirrorPoint });
              co = npTo3d(co, { z: (coBase.get([2]) as number) });
              if (!((invertedPlacementMatrix != null))) throw new Error("AssertionError: inverted_placement_matrix is not None");
              co = np.matmul(invertedPlacementMatrix, co).slice(npXY);
            } else {
              co = this.mirror2dPoint(coBase, { mirrorAxes, mirrorPoint });
            }
            coords.push(co);
          }
          this.setPolylineCoords(c, coords);
        } else if ((c.isA("IfcCircle") || c.isA("IfcEllipse"))) {
          basePosition = c.Position.Location.Coordinates;
          newPosition = this.mirror2dPoint(basePosition, { mirrorAxes, mirrorPoint });
          c.Position.Location.Coordinates = ifcSafeVectorType(newPosition);
        } else if (c.isA("IfcExtrudedAreaSolid")) {
          const placementMatrix_ = util_placement.getPlacement({ placement: c.Position }).slice(":3", ":3");
          basePosition = c.Position.Location.Coordinates;
          newPosition = this.mirror2dPoint(basePosition[npXY], { mirrorAxes, mirrorPoint });
          newPosition = npTo3d(newPosition, { z: basePosition[npZ] });
          c.Position.Location.Coordinates = ifcSafeVectorType(newPosition);
          this.translate(c.SweptArea.OuterCurve, basePosition[npXY]);
          this.mirror(c.SweptArea.OuterCurve, { mirrorAxes, mirrorPoint, placementMatrix: placementMatrix_ });
          this.translate(c.SweptArea.OuterCurve, np.negative(newPosition.slice(npXY)));
          if (("InnerCurves" in Object(c.SweptArea))) {
            for (const innerCurve of c.SweptArea.InnerCurves) {
              this.translate(innerCurve, basePosition[npXY]);
              this.mirror(innerCurve, { mirrorAxes, mirrorPoint, placementMatrix: placementMatrix_ });
              this.translate(innerCurve, np.negative(newPosition.slice(npXY)));
            }
          }
          const baseExtrudedDirection = c.ExtrudedDirection.DirectionRatios;
          const extrudedDirection = np.matmul(placementMatrix_, np.asarray(baseExtrudedDirection));
          let newDirection = this.mirror2dPoint(extrudedDirection.slice(npXY), { mirrorAxes, mirrorPoint: [0.0, 0.0] });
          newDirection = npTo3d(newDirection, { z: (extrudedDirection.get([npZ]) as number) });
          newDirection = np.matmul(np.linalg.inv(np.ascontiguousarray(placementMatrix_)), newDirection);
          c.ExtrudedDirection.DirectionRatios = ifcSafeVectorType(newDirection);
        } else if (c.isA("IfcTrimmedCurve")) {
          let trimCoords = [c.Trim1[0].Coordinates, c.Trim2[0].Coordinates];
          trimCoords = trimCoords.map((basePosition: any) => (this.mirror2dPoint(basePosition, { mirrorAxes, mirrorPoint })));
          if (Array.from<any>(mirrorAxes).includes(0)) {
            trimCoords = [trimCoords[1], trimCoords[0]];
          }
          trimCoords = ifcSafeVectorType(np.stack(Array.from<any, any>(trimCoords, (row: any) => np.asarray(row))));
          [c.Trim1[0].Coordinates, c.Trim2[0].Coordinates] = trimCoords;
          this.mirror(c.BasisCurve, { mirrorAxes, mirrorPoint });
        } else {
          throw new Error(`${c} is not supported for mirror() method.`);
        }
        processedObjects.push(c);
      }
    }
    return ((multipleObjects || multipleTransformations) ? processedObjects : processedObjects[0]);
  }

  sphere(options: { radius?: number; center?: VectorType; } = {}): ifcopenshell.EntityInstance {
    let { radius = 1.0, center = [0.0, 0.0, 0.0], } = options;
    const ifcPosition = this.createAxis2Placement3d({ position: center });
    return this.file.create("IfcSphere", { Radius: radius, Position: ifcPosition });
  }

  block(options: { position?: VectorType; xLength?: number; yLength?: number; zLength?: number; } = {}): ifcopenshell.EntityInstance {
    let { position = [0.0, 0.0, 0.0], xLength = 1.0, yLength = 1.0, zLength = 1.0, } = options;
    return this.file.create("IfcBlock", [this.createAxis2Placement3d({ position }), xLength, yLength, zLength]);
  }

  halfSpaceSolid(plane: ifcopenshell.EntityInstance, options: { agreementFlag?: boolean; } = {}): ifcopenshell.EntityInstance {
    let { agreementFlag = false, } = options;
    return this.file.create("IfcHalfSpaceSolid", { ...[plane], AgreementFlag: agreementFlag });
  }

  extrude(profileOrCurve: ifcopenshell.EntityInstance, options: { magnitude?: number; position?: VectorType; extrusionVector?: VectorType; positionZAxis?: any; positionXAxis?: VectorType; positionYAxis?: VectorType | null; } = {}): ifcopenshell.EntityInstance {
    let { magnitude = 1.0, position = [0.0, 0.0, 0.0], extrusionVector = [0.0, 0.0, 1.0], positionZAxis = [0.0, 0.0, 1.0], positionXAxis = [1.0, 0.0, 0.0], positionYAxis = null, } = options;
    if (!(magnitude)) {
      throw new Error("Extrusion magnitude must be greater than 0 to be valid.\nRef: https://ifc43-docs.standards.buildingsmart.org/IFC/RELEASE/IFC4x3/HTML/lexical/IfcPositiveLengthMeasure.htm#8.11.2.71.3-Formal-representation");
    }
    if (!(profileOrCurve.isA("IfcProfileDef"))) {
      profileOrCurve = this.profile(profileOrCurve);
    }
    if (positionYAxis?.length > 0) {
      positionZAxis = np.cross(np.asarray(positionXAxis), np.asarray(positionYAxis));
    }
    const ifcPosition = this.createAxis2Placement3d({ position, zAxis: positionZAxis, xAxis: positionXAxis });
    const ifcDirection = this.file.create("IfcDirection", [ifcSafeVectorType(extrusionVector)]);
    const extrudedArea = this.file.create("IfcExtrudedAreaSolid", { SweptArea: profileOrCurve, Position: ifcPosition, ExtrudedDirection: ifcDirection, Depth: magnitude });
    return extrudedArea;
  }

  createSweptDiskSolid(pathCurve: ifcopenshell.EntityInstance, radius: number): ifcopenshell.EntityInstance {
    if ((derived.dim(pathCurve) !== 3)) {
      throw new Error(`Path curve for IfcSweptDiskSolid should be 3D to be valid, currently it has ${derived.dim(pathCurve)} dimensions.
      Ref: https://ifc43-docs.standards.buildingsmart.org/IFC/RELEASE/IFC4x3/HTML/lexical/IfcSweptDiskSolid.htm#8.8.3.42.4-Formal-propositions`);
    }
    const diskSolid = this.file.create("IfcSweptDiskSolid", { Directrix: pathCurve, Radius: radius });
    return diskSolid;
  }

  getRepresentation(context: ifcopenshell.EntityInstance, items: any, options: { representationType?: string; } = {}): ifcopenshell.EntityInstance {
    let { representationType = null, } = options;
    if (!(((items != null && typeof Object(items)[Symbol.iterator] === "function" && !(items instanceof ifcopenshell.EntityInstance))))) {
      items = [items];
    }
    if (!(representationType)) {
      representationType = util_representation.guessType(items);
    }
    return this.file.create((["Vertex", "Edge", "Path", "Face", "Shell"].includes(representationType as any) ? "IfcTopologyRepresentation" : "IfcShapeRepresentation"), { ContextOfItems: context, RepresentationIdentifier: context.ContextIdentifier, RepresentationType: representationType, Items: items });
  }

  deepCopy(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    return util_element.copyDeep(this.file, element);
  }

  extrudeKwargs(axis: string): { [key: string]: [number, number, number] } {
    if ((axis === "Y")) {
      return ({ "position_x_axis": [1, 0, 0] as [number, number, number], "position_z_axis": [0, (-1), 0] as [number, number, number], "extrusion_vector": [0, 0, (-1)] as [number, number, number] });
    } else if ((axis === "X")) {
      return ({ "position_x_axis": [0, 1, 0] as [number, number, number], "position_z_axis": [1, 0, 0] as [number, number, number], "extrusion_vector": [0, 0, 1] as [number, number, number] });
    } else if ((axis === "Z")) {
      return ({ "position_x_axis": [1, 0, 0] as [number, number, number], "position_z_axis": [0, 0, 1] as [number, number, number], "extrusion_vector": [0, 0, 1] as [number, number, number] });
    }
    return null;
  }

  rotateExtrusionKwargsByZ(kwargs: any, angle: number, options: { counterClockwise?: boolean; } = {}): { [key: string]: VectorType } {
    let { counterClockwise = false, } = options;
    const rot = npRotationMatrix((-angle), 3, { axis: "Z" });
    kwargs = ({ ...kwargs });
    kwargs["position_x_axis"] = np.matmul(rot, ndarray.asarray(kwargs["position_x_axis"]));
    kwargs["position_z_axis"] = np.matmul(rot, ndarray.asarray(kwargs["position_z_axis"]));
    return kwargs;
  }

  getPolylineCoords(polyline: ifcopenshell.EntityInstance): np.NDArray {
    let coords = null;
    if (polyline.isA("IfcIndexedPolyCurve")) {
      coords = np.stack(Array.from<any, any>(polyline.Points.CoordList, (row: any) => np.asarray(row)));
    } else if (polyline.isA("IfcPolyline")) {
      coords = np.stack(Array.from<any, any>((Array.from<any>(Array.from<any>(polyline.Points).map((p: any) => (p.Coordinates))) as any), (row: any) => np.asarray(row)));
    } else {
      throw new Error(`Unsupported polyline type: ${polyline.isA()}`);
    }
    return coords;
  }

  setPolylineCoords(polyline: ifcopenshell.EntityInstance, coords: any): void {
    let ifcPoints: any;
    if (polyline.isA("IfcIndexedPolyCurve")) {
      polyline.Points.CoordList = ifcSafeVectorType(coords);
    } else if (polyline.isA("IfcPolyline")) {
      ifcPoints = polyline.Points;
      if (!((ifcPoints.length === np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).shape[0]))) throw new Error("AssertionError: len(ifc_points) == len(coords)");
      for (const [point, co] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(ifcPoints), Array.from<any>(ifcSafeVectorType(coords)))) {
        point.Coordinates = co;
      }
    } else {
      throw new Error(`Unsupported polyline type: ${polyline.isA()}`);
    }
  }

  getSimple2dcurveData(coords: any, options: { fillets?: any; filletRadius?: any; closed?: boolean; createIfcCurve?: boolean; } = {}): [Array<VectorType>, Array<Array<number>>, ifcopenshell.EntityInstance | null] {
    let { fillets = [], filletRadius = [], closed = true, createIfcCurve = false, } = options;
    let i: any, p: any, points: any, pointsToRemove: any, prevPoint: any, s: any, segment: any, segments: any, uniquePoints: any, uniquePointsTranslation: any, validSegments: any;
    const removeRedundantPoints = (points: Array<VectorType>, segments: Array<Array<number>>): [Array<VectorType>, Array<Array<number>>] => {
      let i: any, p: any, pointsToRemove: any, s: any, validSegments: any;
      points = points.map((p: any) => ((Array.from<any>(p) as any)));
      segments = [...segments];
      pointsToRemove = [];
      let prevPoint = 0;
      for ([i, p] of Array.from<any, any>(points.slice(1), (v: any, i: number) => [i + 1, v])) {
        if (!((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(p, points[prevPoint])) {
          prevPoint = i;
          continue;
        }
        validSegments = [];
        for (s of segments) {
          s = s.map((ps: any) => (((ps !== i) ? ps : prevPoint)));
          validSegments.push(s);
        }
        segments = validSegments;
        pointsToRemove.push(i);
      }
      validSegments = segments.filter((segment: any) => (new Set<any>(segment).size !== 1));
      points = Array.from<any>(Array.from<any>(points).entries()).filter(([i, point]: any) => !pointsToRemove.includes(i)).map(([i, point]: any) => (point));
      const uniquePoints = [...new Set<any>(Array.from<any>(validSegments).flatMap((v: any) => [...v]))].sort((a: any, b: any) => (a) - (b));
      const uniquePointsTranslation = new Map<any, any>(Array.from<any>(Array.from<any>(uniquePoints).entries()).map(([i, prev]: any) => [prev, i] as const));
      validSegments = validSegments.map((s: any) => (s.map((p: any) => (uniquePointsTranslation.get(p)))));
      return [points, validSegments];
    };

    if ((typeof filletRadius === "number" || (typeof filletRadius === "number" && Number.isInteger(filletRadius)))) {
      filletRadius = Array.from({ length: fillets.length }).flatMap(() => [filletRadius]);
    }
    fillets = new Map<any, any>(Array.from<any>(((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(fillets), Array.from<any>(filletRadius))).map(([fillet, radius]: any) => [fillet, radius] as const));
    segments = [];
    points = [];
    for (const [coI, co] of Array.from<any, any>(coords, (v: any, i: number) => [i + 0, v])) {
      const currentPoint = points.length;
      if (fillets.includes(coI)) {
        const r = fillets[coI];
        const rsb = (r * Math.cos((Math.PI / 4)));
        const rss = (r - rsb);
        const nextCo = np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).slice(`${((coI + 1) % np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).shape[0])}`);
        const previousCo = np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).slice(`${(coI - 1)}`);
        const xDirection = ((((np.asarray(np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).slice(`${coI}`)).get([0]) as number) < (np.asarray(previousCo).get([0]) as number)) || ((np.asarray(np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).slice(`${coI}`)).get([0]) as number) < (np.asarray(nextCo).get([0]) as number))) ? 1 : (-1));
        const yDirection = ((((np.asarray(np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).slice(`${coI}`)).get([1]) as number) < (np.asarray(previousCo).get([1]) as number)) || ((np.asarray(np.stack(Array.from<any, any>(coords, (row: any) => np.asarray(row))).slice(`${coI}`)).get([1]) as number) < (np.asarray(nextCo).get([1]) as number))) ? 1 : (-1));
        const xshiftPoint = [((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a + b : np.add(np.asarray(a), b))(co[0], (r * xDirection)), co[1]];
        const middlePoint = [((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a + b : np.add(np.asarray(a), b))(co[0], (rss * xDirection)), ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a + b : np.add(np.asarray(a), b))(co[1], (rss * yDirection))];
        const yshiftPoint = [co[0], ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a + b : np.add(np.asarray(a), b))(co[1], (r * yDirection))];
        if ((co[1] === (np.asarray(previousCo).get([1]) as number))) {
          points.push(...([xshiftPoint, middlePoint, yshiftPoint] as any));
        } else {
          points.push(...([yshiftPoint, middlePoint, xshiftPoint] as any));
        }
        segments.push([(currentPoint - 1), currentPoint]);
        segments.push([currentPoint, (currentPoint + 1), (currentPoint + 2)]);
      } else {
        points.push(co);
        if ((coI !== 0)) {
          segments.push([(currentPoint - 1), currentPoint]);
        }
      }
    }
    if (closed) {
      segments.push([(points.length - 1), 0]);
    }
    if ((segments[0][0] === (-1))) {
      segments[0][0] = (points.length - 1);
    }
    [points, segments] = removeRedundantPoints(points, segments);
    let ifcCurve = null;
    if (createIfcCurve) {
      const ifcPoints = this.file.create("IfcCartesianPointList2D", [ifcSafeVectorType(points)]);
      const ifcSegments = [];
      for (segment of segments) {
        segment = segment.map((i: any) => ((i + 1)));
        if ((segment.length === 2)) {
          ifcSegments.push(this.file.create("IfcLineIndex", [segment]));
        } else if ((segment.length === 3)) {
          ifcSegments.push(this.file.create("IfcArcIndex", [segment]));
        }
      }
      ifcCurve = this.file.create("IfcIndexedPolyCurve", { Points: ifcPoints, Segments: ifcSegments });
    }
    return [points, segments, ifcCurve];
  }

  createZProfileLipsCurve(FirstFlangeWidth: number, SecondFlangeWidth: number, Depth: number, Girth: number, WallThickness: number, FilletRadius: number): ifcopenshell.EntityInstance {
    let ifcCurve: any, points: any, segments: any;
    const x1 = FirstFlangeWidth;
    const x2 = SecondFlangeWidth;
    const y = (Depth / 2);
    const g = Girth;
    const t = WallThickness;
    const r = FilletRadius;
    const coords = [[((-t) / 2), y], [x2, y], [x2, (y - g)], [(x2 - t), (y - g)], [(x2 - t), (y - t)], [(t / 2), (y - t)], [(t / 2), (-y)], [(-x1), (-y)], [(-x1), ((-y) + g)], [((-x1) + t), ((-y) + g)], [((-x1) + t), ((-y) + t)], [((-t) / 2), ((-y) + t)]];
    [points, segments, ifcCurve] = this.getSimple2dcurveData(coords, { fillets: [0, 1, 4, 5, 6, 7, 10, 11], filletRadius: [(r + t), (r + t), r, r, (r + t), (r + t), r, r], closed: true, createIfcCurve: true });
    if (!(ifcCurve)) throw new Error("AssertionError: ifc_curve");
    return ifcCurve;
  }

  createTransitionArcIfc(width: number, height: number, options: { createIfcCurve?: boolean; } = {}): [SequenceOfVectors, Array<Array<number>>, ifcopenshell.EntityInstance | null] {
    let { createIfcCurve = false, } = options;
    let curveCoords: any, filletRadius: any, fillets: any, points: any, segments: any, transitionArc: any;
    const filletSize = ((width / 2) / height);
    if ((filletSize <= 1)) {
      filletRadius = (height * filletSize);
      curveCoords = [[0.0, 0.0], [0.0, height], [(width * 0.5), height], [width, height], [width, 0.0]];
      fillets = [1, 3];
    } else {
      filletRadius = height;
      curveCoords = [[0.0, 0.0], [0.0, height], [filletRadius, height], [(width - filletRadius), height], [width, height], [width, 0.0]];
      fillets = [1, 4];
    }
    [points, segments, transitionArc] = this.getSimple2dcurveData(curveCoords, { fillets, filletRadius, closed: false, createIfcCurve });
    return [points, segments, transitionArc];
  }

  mesh(points: any, faces: Array<Array<number>>): ifcopenshell.EntityInstance {
    if ((this.file.schema() === "IFC2X3")) {
      return this.facetedBrep(points, faces);
    }
    return this.polygonalFaceSet(points, faces);
  }

  facetedBrep(points: any, faces: Array<Array<number>>): ifcopenshell.EntityInstance {
    const verts = Array.from<any>(ifcSafeVectorType(points)).map((p: any) => (this.file.create("IfcCartesianPoint", [p])));
    faces = faces.map((f: any) => (this.file.create("IfcFace", [[this.file.create("IfcFaceOuterBound", [this.file.create("IfcPolyLoop", [f.map((v: any) => (verts[v]))]), true])]])));
    return this.file.create("IfcFacetedBrep", [this.file.create("IfcClosedShell", [faces])]);
  }

  triangulatedFaceSet(points: any, faces: Array<Array<number>>): ifcopenshell.EntityInstance {
    const ifcPoints = this.file.create("IfcCartesianPointList3D", [ifcSafeVectorType(points)]);
    const ifcFaces = faces.map((face: any) => (face.map((i: any) => ((i + 1))).slice(0, 3)));
    return this.file.create("IfcTriangulatedFaceSet", { Coordinates: ifcPoints, CoordIndex: ifcFaces });
  }

  polygonalFaceSet(points: any, faces: Array<Array<number> | Array<Array<number>>>): ifcopenshell.EntityInstance {
    const isSequenceOfInts = (x: any): boolean => {
      return (((Array.isArray(x) || typeof x === "string")) && !((typeof x === "string" || x instanceof Uint8Array)) && Array.from<any>(Array.from<any>(x).map((el: any) => (((typeof el === "number" && Number.isInteger(el)))))).every(Boolean));
    };

    const isSequenceOfSequenceOfInts = (x: any): boolean => {
      return (((Array.isArray(x) || typeof x === "string")) && !((typeof x === "string" || x instanceof Uint8Array)) && Array.from<any>(Array.from<any>(x).map((el: any) => (isSequenceOfInts(el)))).every(Boolean));
    };

    const incr = (face: any): any => {
      return face.map((i: any) => (((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a + b : np.add(np.asarray(a), b))(i, 1)));
    };

    if (!(Array.from<any>(Array.from<any>(faces).map((f: any) => ((isSequenceOfInts(f) || isSequenceOfSequenceOfInts(f))))).every(Boolean))) {
      throw new Error("Expected a sequence of int or sequence of sequence of int for each face");
    }
    const ifcPoints = this.file.create("IfcCartesianPointList3D", [ifcSafeVectorType(points)]);
    const ifcFaces = faces.map((face: any) => ((isSequenceOfInts(face) ? this.file.create("IfcIndexedPolygonalFace", [incr(face)]) : this.file.create("IfcIndexedPolygonalFaceWithVoids", [incr(face[0]), Array.from<any>(Array.from<any, any>(face.slice(1), (v: any) => (incr)(v)))]))));
    return this.file.create("IfcPolygonalFaceSet", { Coordinates: ifcPoints, Faces: ifcFaces });
  }

  extrudeFaceSet(points: any, magnitude: number, options: { extrusionVector?: VectorType; offset?: VectorType | null; startCap?: boolean; endCap?: boolean; } = {}): ifcopenshell.EntityInstance {
    let { extrusionVector = [0, 0, 1], offset = null, startCap = true, endCap = true, } = options;
    let i: any;
    let startPoints = np.stack(Array.from<any, any>(points, (row: any) => np.asarray(row)));
    if (((offset != null) && (np.any(np.asarray(offset)) as boolean))) {
      startPoints = np.add(startPoints, np.asarray(offset));
    }
    const extrusionOffset = np.multiply(np.asarray(extrusionVector), magnitude);
    const endPoints = np.add(startPoints, extrusionOffset);
    const allPoints = np.vstack([startPoints, endPoints]);
    const faces = [];
    const nVerts = startPoints.shape[0];
    const lastVertI = (nVerts - 1);
    for (i = 0; i < lastVertI; i++) {
      const face = [i, (i + 1), ((nVerts + i) + 1), (nVerts + i)];
      faces.push(face);
    }
    faces.push([lastVertI, 0, (nVerts + 0), (nVerts + lastVertI)]);
    if (endCap) {
      faces.push((Array.from<any>(Array.from({length: (nVerts * 2) - nVerts}, (_, i) => nVerts + i)) as any));
    }
    if (startCap) {
      faces.push((Array.from<any>(Array.from<any>(Array.from({length: nVerts}, (_, i) => i)).reverse()) as any));
    }
    const faceSet = this.polygonalFaceSet(allPoints, faces);
    return faceSet;
  }

  mepTransitionShape(startSegment: ifcopenshell.EntityInstance, endSegment: ifcopenshell.EntityInstance, startLength: number, endLength: number, options: { angle?: number; profileOffset?: VectorType; } = {}): [ifcopenshell.EntityInstance, { [key: string]: any }] | [null, null] {
    let { angle = 30.0, profileOffset = [0.0, 0.0], } = options;
    let angles: any, circleProfile: any, dim: any, endPoints: any, faces: any, i: any, material: any, offsets: any, points: any, rectProfile: any, startPoints: any, verts: any;
    const getProfile = (element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null => {
      const material = util_element.getMaterial(element, { shouldSkipUsage: true });
      if ((material && material.isA("IfcMaterialProfileSet") && (material.MaterialProfiles.length === 1))) {
        return material.MaterialProfiles[0].Profile;
      }
      return null;
    };

    const getCirclePoints = (radius: number, options: { segments?: number; } = {}): any => {
      let { segments = 16, } = options;
      const angles = ((a: number, b: number, n: number) => np.linspace(a, b - (b - a) / n, n))(0, (2 * Math.PI), segments);
      const verts = np.multiply(np.column_stack([np.cos(angles), np.sin(angles), (np.zeros([segments]) as np.NDArray)]), radius);
      return verts;
    };

    const getRectanglePoints = (dim: np.NDArray): any => {
      dim = np.divide(dim, 2);
      const offsets = np.asarray([[1, 1, 0], [(-1), 1, 0], [(-1), (-1), 0], [1, (-1), 0]]);
      return np.multiply(dim, offsets);
    };

    const getDim = (profile: ifcopenshell.EntityInstance, depth: number): any => {
      if (profile.isA("IfcRectangleProfileDef")) {
        return np.asarray([(profile.XDim / 2), (profile.YDim / 2), depth]);
      } else if (profile.isA("IfcCircleProfileDef")) {
        return np.asarray([profile.Radius, profile.Radius, depth]);
      }
      return null;
    };

    const startProfile = getProfile(startSegment);
    const endProfile = getProfile(endSegment);
    if (((startProfile == null) || (endProfile == null))) {
      return [null, null];
    }
    const startHalfDim = getDim(startProfile, startLength);
    const endHalfDim = getDim(endProfile, endLength);
    if (((startHalfDim == null) || (endHalfDim == null))) {
      return [null, null];
    }
    const transitionItems = [];
    const startOffset = np.asarray([0, 0, startLength]);
    const endExtrusionOffset = startOffset.copy();
    let transitionLength = this.mepTransitionLength(startHalfDim, endHalfDim, angle, { profileOffset });
    if ((transitionLength == null)) {
      return [null, null];
    }
    faces = [];
    endExtrusionOffset.set([2], (endExtrusionOffset.get([2]) as number) + transitionLength);
    ((view: any) => np.copyto(view, np.add(view, np.asarray(profileOffset))))(endExtrusionOffset.slice(":2"));
    if ((startProfile.isA("IfcRectangleProfileDef") && endProfile.isA("IfcRectangleProfileDef"))) {
      if ((transitionLength === 0)) {
        return [null, null];
      }
      faces.push(...([[3, 4, 7, 0], [11, 8, 15, 12], [3, 11, 12, 4], [7, 15, 8, 0]] as const));
      faces.push(...([[0, 1, 2, 3], [8, 11, 10, 9], [0, 8, 9, 1], [1, 9, 10, 2], [2, 10, 11, 3], [4, 5, 6, 7], [12, 15, 14, 13], [4, 12, 13, 5], [5, 13, 14, 6], [6, 14, 15, 7]] as const));
      points = [np.multiply(startHalfDim, np.asarray([(-1), (-1), 1])), np.multiply(startHalfDim, np.asarray([(-1), (-1), 0])), np.multiply(startHalfDim, np.asarray([1, (-1), 0])), np.multiply(startHalfDim, np.asarray([1, (-1), 1])), np.add(np.multiply(endHalfDim, np.asarray([1, (-1), 0])), endExtrusionOffset), np.add(np.multiply(endHalfDim, np.asarray([1, (-1), 1])), endExtrusionOffset), np.add(np.multiply(endHalfDim, np.asarray([(-1), (-1), 1])), endExtrusionOffset), np.add(np.multiply(endHalfDim, np.asarray([(-1), (-1), 0])), endExtrusionOffset), np.multiply(startHalfDim, np.asarray([(-1), 1, 1])), np.multiply(startHalfDim, np.asarray([(-1), 1, 0])), np.multiply(startHalfDim, np.asarray([1, 1, 0])), np.multiply(startHalfDim, np.asarray([1, 1, 1])), np.add(np.multiply(endHalfDim, np.asarray([1, 1, 0])), endExtrusionOffset), np.add(np.multiply(endHalfDim, np.asarray([1, 1, 1])), endExtrusionOffset), np.add(np.multiply(endHalfDim, np.asarray([(-1), 1, 1])), endExtrusionOffset), np.add(np.multiply(endHalfDim, np.asarray([(-1), 1, 0])), endExtrusionOffset)];
    } else if ((startProfile.isA("IfcCircleProfileDef") && endProfile.isA("IfcCircleProfileDef"))) {
      if ((transitionLength === 0)) {
        return [null, null];
      }
      const nSegments = 16;
      let firstProfilePoints = getCirclePoints(startProfile.Radius, { segments: nSegments });
      let secondProfilePoints = getCirclePoints(endProfile.Radius, { segments: nSegments });
      faces = [];
      for (i = 0; i < nSegments; i++) {
        const nextI = ((i + 1) % nSegments);
        const face = [i, nextI, (nextI + nSegments), (i + nSegments)];
        faces.push(face);
      }
      transitionItems.push(this.extrudeFaceSet(firstProfilePoints, startLength, { endCap: false }));
      transitionItems.push(this.extrudeFaceSet(secondProfilePoints, endLength, { offset: endExtrusionOffset, startCap: false }));
      firstProfilePoints = np.add(firstProfilePoints, startOffset);
      secondProfilePoints = np.add(secondProfilePoints, endExtrusionOffset);
      points = np.vstack([firstProfilePoints, secondProfilePoints]);
    } else {
      if ((transitionLength === 0)) {
        transitionLength = ((startLength + endLength) / 2);
        endExtrusionOffset.set([2], (endExtrusionOffset.get([2]) as number) + transitionLength);
      }
      const startingWithCircle = startProfile.isA("IfcCircleProfileDef");
      if (startingWithCircle) {
        [circleProfile, rectProfile] = [startProfile, endProfile];
      } else {
        [circleProfile, rectProfile] = [endProfile, startProfile];
      }
      let circlePoints = getCirclePoints(circleProfile.Radius);
      let rectPoints = getRectanglePoints(np.asarray([rectProfile.XDim, rectProfile.YDim, 0]));
      if (startingWithCircle) {
        [startPoints, endPoints] = [circlePoints, rectPoints];
      } else {
        [startPoints, endPoints] = [rectPoints, circlePoints];
      }
      transitionItems.push(this.extrudeFaceSet(startPoints, startLength, { endCap: false }));
      transitionItems.push(this.extrudeFaceSet(endPoints, endLength, { offset: endExtrusionOffset, startCap: false }));
      if (startingWithCircle) {
        circlePoints = np.add(circlePoints, startOffset);
        rectPoints = np.add(rectPoints, endExtrusionOffset);
      } else {
        rectPoints = np.add(rectPoints, startOffset);
        circlePoints = np.add(circlePoints, endExtrusionOffset);
      }
      points = np.concatenate([circlePoints, rectPoints]);
      let transitionFaces = [[0, 19, 16], [0, 16, 1], [1, 16, 2], [2, 16, 3], [3, 16, 4], [4, 16, 17], [4, 17, 5], [5, 17, 6], [6, 17, 7], [7, 17, 8], [8, 17, 18], [8, 18, 9], [9, 18, 10], [10, 18, 11], [11, 18, 12], [12, 18, 19], [12, 19, 13], [13, 19, 14], [14, 19, 15], [15, 19, 0]];
      if (startingWithCircle) {
        transitionFaces = transitionFaces.map((f: any) => (((items: any, step: number): any => { const list = Array.from<any>(items); const ordered = step > 0 ? list : list.reverse(); const kept = ordered.filter((_: any, i: number) => i % Math.abs(step) === 0); return typeof items === "string" ? kept.join("") : kept; })(f, (-1))));
      }
      faces.push(...transitionFaces);
    }
    const faceSet = this.polygonalFaceSet(points, faces);
    transitionItems.push(faceSet);
    const body = util_representation.getContext(this.file, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
    if (!(body)) throw new Error("AssertionError: body");
    const representation = this.getRepresentation(body, transitionItems, { representationType: "Tessellation" });
    const transitionData: any = ({ "start_length": startLength, "end_length": endLength, "angle": angle, "profile_offset": profileOffset, "transition_length": transitionLength, "full_transition_length": ((startLength + transitionLength) + endLength) });
    return [representation, transitionData];
  }

  mepTransitionLength(startHalfDim: VectorArray, endHalfDim: VectorArray, angle: number, options: { profileOffset?: VectorType; verbose?: boolean; } = {}): number | null {
    let { profileOffset = [0.0, 0.0], verbose = false, } = options;
    let calculationArguments: any, length: any, npX: any, npY: any, otherSideAngle: any, requestedAngle: any, sameDimension: any;
    const print = ((...args: any[]) => (verbose ? console.log(...args) : null));
    [npX, npY] = [0, 1];
    const npXY = `:${2}`;
    const offset = npRoundToPrecision(np.asarray(profileOffset), 1);
    let diff = np.subtract(startHalfDim.slice(npXY), endHalfDim.slice(npXY));
    diff = np.abs(diff);
    console.log(`offset = ${profileOffset} / ${offset}`);
    console.log(`diff = ${diff}`);
    calculationArguments = ({ "start_half_dim": startHalfDim, "end_half_dim": endHalfDim, "diff": diff, "offset": offset, "verbose": verbose });
    const checkTransition = (options: { endProfile?: boolean; } = {}): number | null => {
      let { endProfile = false, } = options;
      let requestedAngle: any;
      const length = this.mepTransitionCalculate(calculationArguments["start_half_dim"], calculationArguments["end_half_dim"], calculationArguments["offset"], { endProfile, angle, ...{ ...tupleKeys.keywords(calculationArguments, ["start_half_dim", "end_half_dim", "offset"]) } });
      if ((length == null)) {
        return null;
      }
      const otherSideAngle = this.mepTransitionCalculate(calculationArguments["start_half_dim"], calculationArguments["end_half_dim"], calculationArguments["offset"], { endProfile: !(endProfile), length, ...{ ...tupleKeys.keywords(calculationArguments, ["start_half_dim", "end_half_dim", "offset"]) } });
      if ((otherSideAngle == null)) {
        return null;
      }
      const sameDimension = isX((!(endProfile) ? (diff.get([npY]) as number) : (diff.get([npX]) as number)), 0);
      if ((sameDimension && isX((!(endProfile) ? (offset.get([npY]) as number) : (offset.get([npX]) as number)), 0))) {
        requestedAngle = 90.0;
      } else {
        requestedAngle = angle;
      }
      console.log(`other_side_angle = ${otherSideAngle}, requested_angle = ${requestedAngle}`);
      if (((otherSideAngle < requestedAngle) || isX(otherSideAngle, requestedAngle))) {
        console.log(`final length = ${length}, angle = ${requestedAngle}, other side angle = ${otherSideAngle}`);
        return length;
      }
      return null;
    };

    return (checkTransition() || checkTransition({ endProfile: true }));
  }

  mepTransitionCalculate(startHalfDim: VectorArray, endHalfDim: VectorArray, offset: any, options: { diff?: any; endProfile?: boolean; length?: any; angle?: number | null; verbose?: boolean; } = {}): number | null {
    let { diff = null, endProfile = false, length = null, angle = null, verbose = false, } = options;
    let A: any, B: any, C: any, D: any, h: any, lengthSquared: any, npX: any, npY: any, t: any, testedAngle: any;
    const print = ((...args: any[]) => (verbose ? console.log(...args) : null));
    if ((diff == null)) {
      diff = np.subtract(startHalfDim.slice(":2"), endHalfDim.slice(":2"));
      diff = np.abs(diff);
    }
    [npX, npY] = [0, 1];
    const npYX = [1, 0];
    diff = diff;
    offset = offset;
    if (endProfile) {
      [diff, offset] = [diff.iindex(np.asarray(npYX)), offset.iindex(np.asarray(npYX))];
    }
    const sameDimension = isX((diff.get([0]) as number), 0);
    const a = ((diff.get([npX]) as number) + (offset.get([npX]) as number));
    const b = ((diff.get([npX]) as number) - (offset.get([npX]) as number));
    if ((length == null)) {
      if (!(sameDimension)) {
        if (!((angle != null))) throw new Error("AssertionError: angle is not None");
        t = Math.tan(((v: number) => v * Math.PI / 180)(angle));
        const h0 = ((((a ** 2) + (((4 * a) * b) * (t ** 2))) + ((2 * a) * b)) + (b ** 2));
        if ((h0 < 0)) {
          console.log(`B. Coulndn't calculate transition length for angle = ${angle}, offset = ${offset}, diff = ${diff}`);
          return null;
        }
        h = (((a + b) + Math.sqrt(h0)) / (2 * t));
        lengthSquared = ((h ** 2) - ((offset.get([npY]) as number) ** 2));
        if ((lengthSquared <= 0)) {
          console.log(`B. angle = ${angle} requires h = ${h} which is not possible with y offset = ${(offset.get([npY]) as number)}`);
          return null;
        }
        length = Math.sqrt(lengthSquared);
        if (verbose) {
          A = np.multiply((endProfile ? endHalfDim : startHalfDim), np.asarray([1, 0, 0]));
          const endProfileOffset = npTo3d(offset, { z: length });
          D = np.multiply((endProfile ? startHalfDim : endHalfDim), np.asarray([1, 0, 0]));
          [B, C] = [np.negative(A), np.negative(D)];
          C = np.add(C, endProfileOffset);
          D = np.add(D, endProfileOffset);
          testedAngle = ((v: number) => v * 180 / Math.PI)(npAngle(np.subtract(A, D), np.subtract(B, C)));
          console.log(`A. length = ${length}, requested angle = ${angle}, tested angle = ${testedAngle}`);
        }
      } else if (isX((offset.get([npX]) as number), 0)) {
        angle = 90;
        h = ((startHalfDim.get([npX]) as number) / Math.tan(((v: number) => v * Math.PI / 180)((angle / 2))));
        lengthSquared = ((h ** 2) - ((offset.get([npY]) as number) ** 2));
        if ((lengthSquared <= 0)) {
          console.log(`B. angle = ${angle} requires h = ${h} which is not possible with y offset = ${(offset.get([npY]) as number)}`);
          return null;
        }
        length = Math.sqrt(lengthSquared);
        if (verbose) {
          const O = (np.zeros([3]) as np.NDArray);
          A = np.add(np.asarray([(-(startHalfDim.get([npX]) as number)), 0, length]), npTo3d(offset));
          B = np.multiply(A, np.asarray([(-1), 1, 1]));
          testedAngle = ((v: number) => v * 180 / Math.PI)(npAngle(np.subtract(A, O), np.subtract(B, O)));
          console.log(`B. length = ${length}, requested angle = ${angle}, tested angle = ${testedAngle}`);
        }
      } else {
        if (!((angle != null))) throw new Error("AssertionError: angle is not None");
        h = ((offset.get([npX]) as number) / Math.tan(((v: number) => v * Math.PI / 180)(angle)));
        lengthSquared = ((h ** 2) - ((offset.get([npY]) as number) ** 2));
        if ((lengthSquared <= 0)) {
          console.log(`C. angle = ${angle} requires h = ${h} which is not possible with y offset = ${(offset.get([npY]) as number)}`);
          return null;
        }
        length = Math.sqrt(lengthSquared);
        if (verbose) {
          A = np.asarray([(-(startHalfDim.get([npX]) as number)), 0, 0]);
          const H = np.add(A, np.asarray([0, 0, length]));
          H.set([npY], (H.get([npY]) as number) + (offset.get([npY]) as number));
          D = H.copy();
          D.set([npX], (D.get([npX]) as number) + (offset.get([npX]) as number));
          testedAngle = ((v: number) => v * 180 / Math.PI)(npAngle(np.subtract(H, A), np.subtract(D, A)));
          console.log(`C. length = ${length}, requested angle = ${angle}, tested angle = ${testedAngle}`);
        }
      }
      return length;
    } else if ((angle == null)) {
      if (!(sameDimension)) {
        if ((length === 0)) {
          return 0;
        }
        h = Math.sqrt(((length ** 2) + ((offset.get([npY]) as number) ** 2)));
        t = (((-h) * (a + b)) / ((a * b) - (h ** 2)));
        angle = ((v: number) => v * 180 / Math.PI)(Math.atan(t));
      } else {
        h = Math.sqrt(((length ** 2) + ((offset.get([npY]) as number) ** 2)));
        if (isX((offset.get([npX]) as number), 0)) {
          angle = ((v: number) => v * 180 / Math.PI)((2 * Math.atan(((startHalfDim.get([npX]) as number) / h))));
        } else {
          angle = ((v: number) => v * 180 / Math.PI)(Math.atan(((offset.get([npX]) as number) / h)));
        }
      }
      return angle;
    }
    return null;
  }

  mepBendShape(segment: any, startLength: number, endLength: number, angle: number, radius: number, bendVector: VectorType, flipZAxis: boolean): [ifcopenshell.EntityInstance, { [key: string]: any }] {
    let angles: any, arcPoints: any, bend: any, bendPath: any, extrusionKwargs: any, innerPoints: any, material: any, offset: any, outerPoints: any, outerR: any, points: any, polylinePoints: any, profile: any, profileCurve: any, r: any, repItems: any, tangent: any, thetaSegments: any, xAxis: any;
    const getProfile = (element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null => {
      const material = util_element.getMaterial(element, { shouldSkipUsage: true });
      if ((material && material.isA("IfcMaterialProfileSet") && (material.MaterialProfiles.length === 1))) {
        return material.MaterialProfiles[0].Profile;
      }
      return null;
    };

    const getDim = (profile: ifcopenshell.EntityInstance, depth: number): any => {
      if (profile.isA("IfcRectangleProfileDef")) {
        return np.asarray([(profile.XDim / 2), (profile.YDim / 2), depth]);
      } else if (profile.isA("IfcCircleProfileDef")) {
        return np.asarray([profile.Radius, profile.Radius, depth]);
      }
      return null;
    };

    const npZ = 2;
    const siConversion = util_unit.calculateUnitScale(this.file);
    profile = getProfile(segment);
    if (!(profile)) throw new Error("AssertionError: profile");
    const isCircularProfile = profile.isA("IfcCircleProfileDef");
    const profileDim = getDim(profile, startLength);
    if (!((profileDim != null))) throw new Error("AssertionError: profile_dim is not None");
    const roundedBendVector = npRoundToPrecision(bendVector, siConversion);
    const lateralAxis = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(Array.from({length: 2}, (_, i) => i)).filter((i: any) => !(isX((roundedBendVector.get([i]) as number), 0))));
    const nonLateralAxis = ((lateralAxis === 0) ? 1 : 0);
    const lateralSign = Math.sign((np.asarray(bendVector).get([lateralAxis]) as number));
    const zSign = (flipZAxis ? (-1) : 1);
    repItems = [];
    const O = (np.zeros([3]) as np.NDArray);
    O.set([lateralAxis], ((radius + (profileDim.get([lateralAxis]) as number)) * lateralSign));
    const theta = angle;
    const getCirclePoints = (angles: VectorArray, radius: number): any => {
      angles = np.subtract(angles, (Math.PI / 2));
      const points = (np.zeros([angles.shape[0], 3]) as np.NDArray);
      np.copyto(points.slice(":", `${npZ}`), np.multiply(np.multiply(np.asarray(zSign), np.cos(angles)), radius));
      np.copyto(points.slice(":", `${lateralAxis}`), np.multiply(np.multiply(np.asarray(lateralSign), np.sin(angles)), radius));
      return points;
    };

    const getCircleTangent = (angle: number): any => {
      const tangent = (np.zeros([3]) as np.NDArray);
      tangent.set([npZ], (Math.cos(angle) * zSign));
      tangent.set([lateralAxis], (Math.sin(angle) * lateralSign));
      return tangent;
    };

    const getBendRepresentationItem = (): ifcopenshell.EntityInstance => {
      let arcPoints: any, bend: any, points: any, r: any, thetaSegments: any;
      r = radius;
      thetaSegments = np.asarray([0.0, (theta / 2), theta]);
      if (isCircularProfile) {
        r += (profileDim.get([lateralAxis]) as number);
        points = getCirclePoints(thetaSegments, r);
        arcPoints = [1];
      } else {
        const outerR = (r + (2 * (profileDim.get([lateralAxis]) as number)));
        const outerPoints = getCirclePoints(thetaSegments.slice("::-1"), outerR);
        if (isX(r, 0)) {
          points = getCirclePoints((np.full([1], theta) as np.NDArray), r);
          points = np.vstack([points, outerPoints]);
          arcPoints = [2];
        } else {
          const innerPoints = getCirclePoints(thetaSegments, r);
          points = np.vstack([innerPoints, outerPoints]);
          arcPoints = [1, 4];
        }
      }
      points = np.add(points, O);
      const offset = (np.zeros([3]) as np.NDArray);
      offset.set([npZ], (zSign * startLength));
      if (isCircularProfile) {
        const bendPath = this.polyline(points, { closed: false, positionOffset: offset, arcPoints });
        bend = this.createSweptDiskSolid(bendPath, (profileDim.get([lateralAxis]) as number));
      } else {
        offset.set([nonLateralAxis], (-(profileDim.get([nonLateralAxis]) as number)));
        const extrusionKwargs = this.extrudeKwargs("XY"[nonLateralAxis]);
        const polylinePoints = points.slice(":", [lateralAxis, npZ]);
        const profileCurve = this.polyline(polylinePoints, { closed: true, arcPoints });
        bend = this.extrude(this.profile(profileCurve), { magnitude: ((profileDim.get([nonLateralAxis]) as number) * 2), position: offset, ...{ ...tupleKeys.keywords(extrusionKwargs, []) } });
      }
      return bend;
    };

    repItems.push(getBendRepresentationItem());
    if (startLength) {
      repItems.push(this.extrude(profile, { magnitude: startLength, extrusionVector: [0, 0, zSign] }));
    }
    if (endLength) {
      const endPosition = np.add(O, getCirclePoints((np.full([1], theta) as np.NDArray), (radius + (profileDim.get([lateralAxis]) as number))).slice("0"));
      endPosition.set([npZ], (endPosition.get([npZ]) as number) + (startLength * zSign));
      const zAxis = getCircleTangent(theta);
      const extrudeKwargs: any = ({ "position_z_axis": zAxis, "extrusion_vector": [0, 0, 1] as [number, number, number] });
      if ((lateralAxis === 0)) {
        xAxis = np.cross(zAxis, np.asarray([0, 1, 0]));
      } else {
        xAxis = [1, 0, 0];
      }
      extrudeKwargs["position_x_axis"] = xAxis;
      repItems.push(this.extrude(profile, { magnitude: endLength, position: endPosition, ...{ ...tupleKeys.keywords(extrudeKwargs, []) } }));
    }
    const body = util_representation.getContext(this.file, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
    if (!(body)) throw new Error("AssertionError: body");
    const rep = this.getRepresentation(body, repItems);
    const bendData: any = ({ "start_length": startLength, "end_length": endLength, "radius": radius, "angle": ((v: number) => v * 180 / Math.PI)(theta), "lateral_axis": lateralAxis, "lateral_sign": lateralSign, "z_axis_sign": (flipZAxis ? (-1) : 1), "main_profile_dimension": (profileDim.get([lateralAxis]) as number) });
    return [rep, bendData];
  }

}
