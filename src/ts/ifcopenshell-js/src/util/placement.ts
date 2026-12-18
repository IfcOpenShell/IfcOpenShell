// Transpiled from src/ifcopenshell-python/ifcopenshell/util/placement.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as geom from "../geom/index.js";
import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_unit from "../util/unit.js";

export type MatrixType = np.NDArray;

export function a2p(o: Iterable<number> | np.NDArray, z: any, x: any): MatrixType {
  x = np.divide(ndarray.asarray(x), (np.linalg.norm(ndarray.asarray(x)) as number));
  z = np.divide(ndarray.asarray(z), (np.linalg.norm(ndarray.asarray(z)) as number));
  let y = np.cross(ndarray.asarray(z), ndarray.asarray(x));
  y = np.divide(y, (np.linalg.norm(y) as number));
  x = np.cross(y, ndarray.asarray(z));
  const r = (np.eye(4) as np.NDArray);
  np.copyto(r.slice(":-1", ":-1"), np.stack([ndarray.asarray(x), y, ndarray.asarray(z)]));
  np.copyto(r.slice("-1", ":-1"), ndarray.asarray(o));
  return r.T;
}

export function getPlacement(options: { placement?: ifcopenshell.EntityInstance | null; shouldReturnSi?: boolean; } = {}): MatrixType {
  let { placement = null, shouldReturnSi = false, } = options;
  let mat4: any;
  if ((placement == null)) {
    return (np.eye(4) as np.NDArray);
  }
  mat4 = ndarray.asarray(geom.matrixComponents(geom.mapShape(new geom.Settings(), placement)));
  if (!(shouldReturnSi)) {
    const factor = util_unit.calculateUnitScale(placement.file());
    ((view: any) => np.copyto(view, np.divide(view, factor)))(mat4.slice(":3", "3"));
  }
  return mat4;
}

export function _operatorPlacement(inst: ifcopenshell.EntityInstance, shouldReturnSi: boolean): MatrixType {
  let coordinates: any, directions: any, ratios: any;
  let origin = (np.zeros([3]) as np.NDArray);
  coordinates = inst.LocalOrigin.Coordinates;
  np.copyto(origin.slice(`:${coordinates.length}`), np.asarray(coordinates));
  if (shouldReturnSi) {
    origin = np.multiply(origin, util_unit.calculateUnitScale(inst.file()));
  }
  const axes = (np.eye(3) as np.NDArray);
  directions = [inst.Axis1, inst.Axis2, ("Axis3" in Object(inst) ? inst["Axis3"] : null)];
  for (const [axis, direction] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>((axes as Iterable<np.NDArray>)), Array.from<any>(directions))) {
    if (direction) {
      ratios = direction.DirectionRatios;
      np.copyto(axis.slice(`:${ratios.length}`), np.asarray(ratios));
    }
  }
  const matrix = a2p(origin, axes.slice("2"), axes.slice("0"));
  if (((matrix.slice(":3", "1").dot(axes.slice("1")) as number) < 0.0)) {
    ((view: any) => np.copyto(view, np.multiply(view, (-1.0))))(matrix.slice(":3", "1"));
  }
  const scale = (inst.Scale || 1.0);
  const scales = [scale, scale, (inst.isA("IfcCartesianTransformationOperator3D") ? scale : 1.0)];
  if (inst.isA("IfcCartesianTransformationOperator3DnonUniform")) {
    scales[1] = ((inst.Scale2 != null) ? inst.Scale2 : scale);
    scales[2] = ((inst.Scale3 != null) ? inst.Scale3 : scale);
  } else if (inst.isA("IfcCartesianTransformationOperator2DnonUniform")) {
    scales[1] = ((inst.Scale2 != null) ? inst.Scale2 : scale);
  }
  ((view: any) => np.copyto(view, np.multiply(view, np.asarray(scales))))(matrix.slice(":3", ":3"));
  return matrix;
}

export function getMappeditemTransformation(item: ifcopenshell.EntityInstance): MatrixType {
  return np.matmul(getPlacement({ placement: item.MappingTarget }), getPlacement({ placement: item.MappingSource.MappingOrigin }));
}

export function getStoreyElevation(storey: ifcopenshell.EntityInstance): number {
  if (storey.ObjectPlacement) {
    const matrix = getPlacement({ placement: storey.ObjectPlacement });
    return (matrix.slice("2").get([3]) as number);
  }
  return (("Elevation" in Object(storey) ? storey["Elevation"] : 0.0) || 0.0);
}

export function getGridAxisCoordinates(axis: ifcopenshell.EntityInstance): np.NDArray {
  let count: any, edge: any, end: any, item: any, points: any, segment: any, tolerance: any;
  const curve = axis.AxisCurve;
  if ((curve == null)) {
    throw new Error(`IfcGridAxis #${axis.id()} ${JSON.stringify(axis.AxisTag)} has no AxisCurve`);
  }
  const grids = ((axis.PartOfU.length > 0) ? axis.PartOfU : ((axis.PartOfV.length > 0) ? axis.PartOfV : axis.PartOfW));
  if (!(grids.length > 0)) {
    throw new Error(`IfcGridAxis #${axis.id()} ${JSON.stringify(axis.AxisTag)} belongs to no IfcGrid`);
  }
  const settings = new geom.Settings();
  function sample(item: any): Array<np.NDArray> {
    let end: any, points: any, tolerance: any;
    if ((["LOOP"].includes(item.kind()))) {
      points = [];
      tolerance = settings.get("precision");
      for (const edge of geom.loopEdges(item)) {
        let segment = sample(edge);
        if ((points.length > 0 && ((np.linalg.norm(np.subtract(points.at(-1).copy(), segment[0])) as number) < tolerance))) {
          segment = segment.slice(1);
        }
        points.push(...(segment as any));
      }
      if ((geom.loopClosed(item) && (points.length > 1) && ((np.linalg.norm(np.subtract(points[0].copy(), points.at(-1))) as number) > tolerance))) {
        points.push(points[0]);
      }
      return points;
    }
    if ((["EDGE"].includes(item.kind()))) {
      end = 1.0;
    } else if ((["CIRCLE"].includes(item.kind()) || ["ELLIPSE"].includes(item.kind()))) {
      end = (2 * Math.PI);
    } else {
      throw new Error(`IfcGridAxis #${axis.id()} ${JSON.stringify(axis.AxisTag)} has an unbounded ${curve.isA()} as AxisCurve`);
    }
    const count = (geom.curvePolygon(settings, item).length - 1);
    return Array.from({length: (count + 1)}, (_, i) => i).map((i: any) => (geom.curveEvaluate(item, 0, ((end * i) / count))));
  }

  try {
    item = geom.mapShape(settings, curve);
    if ((item == null)) {
      throw new Error(`IfcGridAxis #${axis.id()} ${JSON.stringify(axis.AxisTag)} has an AxisCurve that can not be interpreted`);
    }
    if ((["FUNCTION_ITEM", "FUNCTOR_ITEM", "PIECEWISE_FUNCTION", "GRADIENT_FUNCTION", "CANT_FUNCTION", "OFFSET_FUNCTION"].includes(item.kind()))) {
      const evaluator = geom.functionItemEvaluator(settings, item);
      points = Array.from<any>(evaluator.evaluationPoints()).map((u: any) => (np.stack(Array.from<any, any>(geom.evaluateAt(evaluator, u), (row: any) => np.asarray(row))).slice(":3", "3")));
    } else {
      points = sample(item);
    }
  } catch (error) {
    throw new Error(`IfcGridAxis #${axis.id()} ${JSON.stringify(axis.AxisTag)} has an AxisCurve that can not be interpreted: ${error}`);
  }
  const local = (np.ones([points.length, 4]) as np.NDArray);
  np.copyto(local.slice(":", ":3"), np.divide(np.stack(Array.from<any, any>(points, (row: any) => np.asarray(row))), util_unit.calculateUnitScale(axis.file())));
  const matrix = getPlacement({ placement: grids[0].ObjectPlacement });
  return np.matmul(matrix, local.T).T.slice(":", ":3");
}

export function rotation(angle: number, axis: string, options: { isDegrees?: any; } = {}): MatrixType {
  let { isDegrees = true, } = options;
  let cos: any, sin: any;
  const theta = (isDegrees ? ((v: number) => v * Math.PI / 180)(angle) : angle);
  [cos, sin] = [Math.cos(theta), Math.sin(theta)];
  if ((axis === "X")) {
    return ndarray.asarray([[1, 0, 0, 0], [0, cos, (-sin), 0], [0, sin, cos, 0], [0, 0, 0, 1]]);
  } else if ((axis === "Y")) {
    return ndarray.asarray([[cos, 0, sin, 0], [0, 1, 0, 0], [(-sin), 0, cos, 0], [0, 0, 0, 1]]);
  } else if ((axis === "Z")) {
    return ndarray.asarray([[cos, (-sin), 0, 0], [sin, cos, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]);
  }
  return null;
}
