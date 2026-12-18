// Transpiled from src/ifcopenshell-python/ifcopenshell/util/geolocation.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_element from "../util/element.js";
import * as util_placement from "../util/placement.js";

export type MatrixType = np.NDArray;

export type HelmertTransformation = { e: number; n: number; h: number; xaa: number; xao: number; scale: number; factor_x: number; factor_y: number; factor_z: number; }; export const HelmertTransformation = (e: number, n: number, h: number, xaa: number, xao: number, scale: number, factorX: number, factorY: number, factorZ: number): HelmertTransformation => ({ e, n, h, xaa, xao, scale, factor_x: factorX, factor_y: factorY, factor_z: factorZ });

export function dms2dd(degrees: number, minutes: number, seconds: number, options: { us?: number; } = {}): number {
  let { us = 0, } = options;
  const allPositiveOrZero = ((degrees >= 0) && (minutes >= 0) && (seconds >= 0) && (us >= 0));
  const allNegativeOrZero = ((degrees <= 0) && (minutes <= 0) && (seconds <= 0) && (us <= 0));
  if (!((allPositiveOrZero || allNegativeOrZero))) throw new Error("AssertionError: all_positive_or_zero or all_negative_or_zero");
  return (((degrees + (minutes / 60.0)) + (seconds / 3600.0)) + (us / 3600000000.0));
}

export function dd2dms(dd: number, options: { useUs?: boolean; } = {}): [number, number, number, number] | [number, number, number] {
  let { useUs = false, } = options;
  let degrees: any, minutes: any, seconds: any;
  const sign = ((dd < 0) ? (-1) : 1);
  let nanoseconds = Math.round((Math.abs(dd) * 3600000000000));
  [degrees, nanoseconds] = ((a: number, b: number) => [Math.floor(a / b), a - Math.floor(a / b) * b])(nanoseconds, 3600000000000);
  [minutes, nanoseconds] = ((a: number, b: number) => [Math.floor(a / b), a - Math.floor(a / b) * b])(nanoseconds, 60000000000);
  if (useUs) {
    [seconds, nanoseconds] = ((a: number, b: number) => [Math.floor(a / b), a - Math.floor(a / b) * b])(nanoseconds, 1000000000);
    const microseconds = Math.floor((nanoseconds + 500) / 1000);
    return [(sign * degrees), (sign * minutes), (sign * seconds), (sign * microseconds)];
  }
  return [(sign * degrees), (sign * minutes), ((sign * nanoseconds) / 1000000000)];
}

export function xyz2enh(x: number, y: number, z: number, options: { eastings?: number; northings?: number; orthogonalHeight?: number; xAxisAbscissa?: number; xAxisOrdinate?: number; scale?: number; factorX?: number; factorY?: number; factorZ?: number; } = {}): [number, number, number] {
  let { eastings = 0.0, northings = 0.0, orthogonalHeight = 0.0, xAxisAbscissa = 1.0, xAxisOrdinate = 0.0, scale = 1.0, factorX = 1.0, factorY = 1.0, factorZ = 1.0, } = options;
  const theta = Math.atan2(xAxisOrdinate, xAxisAbscissa);
  eastings = (((((scale * factorX) * Math.cos(theta)) * x) - (((scale * factorY) * Math.sin(theta)) * y)) + eastings);
  northings = (((((scale * factorX) * Math.sin(theta)) * x) + (((scale * factorY) * Math.cos(theta)) * y)) + northings);
  const height = (((scale * factorZ) * z) + orthogonalHeight);
  return [eastings, northings, height];
}

export function autoXyz2enh(ifcFile: ifcopenshell.File, x: number, y: number, z: number, options: { shouldReturnInMapUnits?: boolean; } = {}): [number, number, number] {
  let { shouldReturnInMapUnits = true, } = options;
  const parameters = getHelmertTransformationParameters(ifcFile);
  if (!(parameters)) {
    return [x, y, z];
  }
  const wcs = getWcs(ifcFile);
  if ((wcs != null)) {
    [x, y, z] = [...(np.matmul(np.linalg.inv(np.ascontiguousarray(wcs)), np.asarray([x, y, z, 1])).slice(":3") as Iterable<number>)];
  }
  const enh = xyz2enh(x, y, z, { eastings: parameters.e, northings: parameters.n, orthogonalHeight: parameters.h, xAxisAbscissa: parameters.xaa, xAxisOrdinate: parameters.xao, scale: parameters.scale, factorX: parameters.factor_x, factorY: parameters.factor_y, factorZ: parameters.factor_z });
  if (shouldReturnInMapUnits) {
    return enh;
  }
  return [(enh[0] / parameters.scale), (enh[1] / parameters.scale), (enh[2] / parameters.scale)];
}

export function autoEnh2xyz(ifcFile: ifcopenshell.File, easting: number, northing: number, height: number, options: { isSpecifiedInMapUnits?: boolean; } = {}): [number, number, number] {
  let { isSpecifiedInMapUnits = true, } = options;
  const parameters = getHelmertTransformationParameters(ifcFile);
  if (!(parameters)) {
    return [easting, northing, height];
  }
  if (!(isSpecifiedInMapUnits)) {
    easting *= parameters.scale;
    northing *= parameters.scale;
    height *= parameters.scale;
  }
  let xyz = enh2xyz(easting, northing, height, { eastings: parameters.e, northings: parameters.n, orthogonalHeight: parameters.h, xAxisAbscissa: parameters.xaa, xAxisOrdinate: parameters.xao, scale: parameters.scale, factorX: parameters.factor_x, factorY: parameters.factor_y, factorZ: parameters.factor_z });
  const wcs = getWcs(ifcFile);
  if ((wcs != null)) {
    xyz = (Array.from<any>((np.matmul(wcs, ndarray.asarray([...xyz, 1])).slice(":3") as Iterable<number>)) as any);
  }
  return xyz;
}

export function getHelmertTransformationParameters(ifcFile: ifcopenshell.File): HelmertTransformation | null {
  let e: any, factorX: any, factorY: any, factorZ: any, h: any, n: any, scale: any, xaa: any, xao: any;
  if ((ifcFile.schema() === "IFC2X3")) {
    const project = ifcFile.byType("IfcProject")[0];
    const pset = util_element.getPset(project, "ePSet_MapConversion");
    if (!(Object.keys(pset ?? {}).length > 0)) {
      return null;
    }
    e = Number((((d: any, k: any) => (k in Object(d) ? d[k] : null))(pset, "Eastings") || 0));
    n = Number((((d: any, k: any) => (k in Object(d) ? d[k] : null))(pset, "Northings") || 0));
    h = Number((((d: any, k: any) => (k in Object(d) ? d[k] : null))(pset, "OrthogonalHeight") || 0));
    xaa = Number((((d: any, k: any) => (k in Object(d) ? d[k] : null))(pset, "XAxisAbscissa") || 0));
    xao = Number((((d: any, k: any) => (k in Object(d) ? d[k] : null))(pset, "XAxisOrdinate") || 0));
    scale = Number((((d: any, k: any) => (k in Object(d) ? d[k] : null))(pset, "Scale") || 1));
    factorX = factorY = factorZ = 1;
  } else {
    const operations = ifcFile.byType("IfcCoordinateOperation");
    if (!(operations.length > 0)) {
      return null;
    }
    const conversion = operations[0];
    if (conversion.isA("IfcMapConversion")) {
      e = (conversion.Eastings || 0);
      n = (conversion.Northings || 0);
      h = (conversion.OrthogonalHeight || 0);
      xaa = (conversion.XAxisAbscissa || 0);
      xao = (conversion.XAxisOrdinate || 0);
      scale = (conversion.Scale || 1);
      if ((conversion.isA() === "IfcMapConversionScaled")) {
        factorX = conversion.FactorX;
        factorY = conversion.FactorY;
        factorZ = conversion.FactorZ;
      } else {
        factorX = factorY = factorZ = 1;
      }
    } else if ((conversion.isA() === "IfcRigidOperation")) {
      e = conversion.FirstCoordinate.wrappedValue;
      n = conversion.SecondCoordinate.wrappedValue;
      h = (conversion.Height || 0);
      xaa = 1.0;
      xao = 0.0;
      scale = factorX = factorY = factorZ = 1;
    } else {
      if (!(false)) throw new Error(String(conversion));
    }
  }
  if ((!(xaa) && !(xao))) {
    xaa = 1.0;
    xao = 0.0;
  }
  return HelmertTransformation(e, n, h, xaa, xao, scale, factorX, factorY, factorZ);
}

export function getCrs(ifcFile: ifcopenshell.File): { [key: string]: any } {
  let operation: any;
  if ((ifcFile.schema() === "IFC2X3")) {
    return util_element.getPset(ifcFile.byType("IfcProject")[0], "ePSet_ProjectedCRS");
  }
  for (const context of ifcFile.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
    if ((operation = context.HasCoordinateOperation).length > 0) {
      return operation[0].TargetCRS.getInfo();
    }
  }
  return null;
}

export function autoZ2e(ifcFile: ifcopenshell.File, z: number, options: { shouldReturnInMapUnits?: boolean; } = {}): number {
  let { shouldReturnInMapUnits = true, } = options;
  const parameters = getHelmertTransformationParameters(ifcFile);
  if (!(parameters)) {
    return z;
  }
  const e = z2e(z, { orthogonalHeight: parameters.h, scale: parameters.scale, factorZ: parameters.factor_z });
  if (shouldReturnInMapUnits) {
    return e;
  }
  return (e / parameters.scale);
}

export function z2e(z: number, options: { orthogonalHeight?: number; scale?: number; factorZ?: number; } = {}): number {
  let { orthogonalHeight = 0.0, scale = 1.0, factorZ = 1.0, } = options;
  return (((scale * factorZ) * z) + orthogonalHeight);
}

export function enh2xyz(e: number, n: number, h: number, options: { eastings?: number; northings?: number; orthogonalHeight?: number; xAxisAbscissa?: number; xAxisOrdinate?: number; scale?: number; factorX?: number; factorY?: number; factorZ?: number; } = {}): [number, number, number] {
  let { eastings = 0.0, northings = 0.0, orthogonalHeight = 0, xAxisAbscissa = 1.0, xAxisOrdinate = 0.0, scale = 1.0, factorX = 1.0, factorY = 1.0, factorZ = 1.0, } = options;
  const theta = Math.atan2(xAxisOrdinate, xAxisAbscissa);
  const sint = Math.sin(theta);
  const cost = Math.cos(theta);
  const x = ((((e - eastings) * cost) + ((n - northings) * sint)) / (scale * factorX));
  const y = ((((eastings - e) * sint) + ((n - northings) * cost)) / (scale * factorY));
  const z = (((h - orthogonalHeight) / scale) / factorZ);
  return [x, y, z];
}

export function local2global(matrix: MatrixType, options: { eastings?: number; northings?: number; orthogonalHeight?: number; xAxisAbscissa?: number; xAxisOrdinate?: number; scale?: number; factorX?: number; factorY?: number; factorZ?: number; } = {}): MatrixType {
  let { eastings = 0.0, northings = 0.0, orthogonalHeight = 0.0, xAxisAbscissa = 1.0, xAxisOrdinate = 0.0, scale = 1.0, factorX = 1.0, factorY = 1.0, factorZ = 1.0, } = options;
  const theta = Math.atan2(xAxisOrdinate, xAxisAbscissa);
  const scaleAndFactorMatrix = np.asarray([[(scale * factorX), 0, 0, 0], [0, (scale * factorY), 0, 0], [0, 0, (scale * factorZ), 0], [0, 0, 0, 1]]);
  const rotationMatrix = np.asarray([[Math.cos(theta), (-Math.sin(theta)), 0, 0], [Math.sin(theta), Math.cos(theta), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]);
  const result = np.matmul(np.matmul(rotationMatrix, scaleAndFactorMatrix), matrix);
  ((view: any) => np.copyto(view, np.divide(view, (np.linalg.norm(result.slice(":3", "0")) as number))))(result.slice(":3", "0"));
  ((view: any) => np.copyto(view, np.divide(view, (np.linalg.norm(result.slice(":3", "1")) as number))))(result.slice(":3", "1"));
  ((view: any) => np.copyto(view, np.divide(view, (np.linalg.norm(result.slice(":3", "2")) as number))))(result.slice(":3", "2"));
  result.set([0, 3], (result.get([0, 3]) as number) + eastings);
  result.set([1, 3], (result.get([1, 3]) as number) + northings);
  result.set([2, 3], (result.get([2, 3]) as number) + orthogonalHeight);
  return result;
}

export function autoLocal2global(ifcFile: ifcopenshell.File, matrix: any, options: { shouldReturnInMapUnits?: boolean; } = {}): MatrixType {
  let { shouldReturnInMapUnits = true, } = options;
  const parameters = getHelmertTransformationParameters(ifcFile);
  if (!(parameters)) {
    return matrix.copy();
  }
  const wcs = getWcs(ifcFile);
  if ((wcs != null)) {
    matrix = np.matmul(np.linalg.inv(np.ascontiguousarray(wcs)), matrix);
  }
  const result = local2global(matrix, { eastings: parameters.e, northings: parameters.n, orthogonalHeight: parameters.h, xAxisAbscissa: parameters.xaa, xAxisOrdinate: parameters.xao, scale: parameters.scale, factorX: parameters.factor_x, factorY: parameters.factor_y, factorZ: parameters.factor_z });
  if (shouldReturnInMapUnits) {
    return result;
  }
  ((view: any) => np.copyto(view, np.divide(view, parameters.scale)))(result.slice(":3", "3"));
  return result;
}

export function global2local(matrix: MatrixType, options: { eastings?: number; northings?: number; orthogonalHeight?: number; xAxisAbscissa?: number; xAxisOrdinate?: number; scale?: number; factorX?: number; factorY?: number; factorZ?: number; } = {}): MatrixType {
  let { eastings = 0.0, northings = 0.0, orthogonalHeight = 0.0, xAxisAbscissa = 1.0, xAxisOrdinate = 0.0, scale = 1.0, factorX = 1.0, factorY = 1.0, factorZ = 1.0, } = options;
  const theta = Math.atan2(xAxisOrdinate, xAxisAbscissa);
  const scaleAndFactorMatrix = np.asarray([[(scale * factorX), 0, 0, 0], [0, (scale * factorY), 0, 0], [0, 0, (scale * factorZ), 0], [0, 0, 0, 1]]);
  const rotationMatrix = np.asarray([[Math.cos(theta), (-Math.sin(theta)), 0, 0], [Math.sin(theta), Math.cos(theta), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]);
  let result = matrix.copy();
  result.set([0, 3], (result.get([0, 3]) as number) - eastings);
  result.set([1, 3], (result.get([1, 3]) as number) - northings);
  result.set([2, 3], (result.get([2, 3]) as number) - orthogonalHeight);
  result = np.matmul(np.matmul(np.linalg.inv(np.ascontiguousarray(scaleAndFactorMatrix)), np.linalg.inv(np.ascontiguousarray(rotationMatrix))), result);
  ((view: any) => np.copyto(view, np.divide(view, (np.linalg.norm(result.slice(":3", "0")) as number))))(result.slice(":3", "0"));
  ((view: any) => np.copyto(view, np.divide(view, (np.linalg.norm(result.slice(":3", "1")) as number))))(result.slice(":3", "1"));
  ((view: any) => np.copyto(view, np.divide(view, (np.linalg.norm(result.slice(":3", "2")) as number))))(result.slice(":3", "2"));
  return result;
}

export function autoGlobal2local(ifcFile: ifcopenshell.File, matrix: any, options: { isSpecifiedInMapUnits?: boolean; } = {}): MatrixType {
  let { isSpecifiedInMapUnits = true, } = options;
  const parameters = getHelmertTransformationParameters(ifcFile);
  if (!(parameters)) {
    return matrix.copy();
  }
  if (!(isSpecifiedInMapUnits)) {
    matrix = matrix.copy();
    ((view: any) => np.copyto(view, np.multiply(view, parameters.scale)))(matrix.slice(":3", "3"));
  }
  const result = global2local(matrix, { eastings: parameters.e, northings: parameters.n, orthogonalHeight: parameters.h, xAxisAbscissa: parameters.xaa, xAxisOrdinate: parameters.xao, scale: parameters.scale, factorX: parameters.factor_x, factorY: parameters.factor_y, factorZ: parameters.factor_z });
  const wcs = getWcs(ifcFile);
  if ((wcs != null)) {
    return np.matmul(wcs, result);
  }
  return result;
}

export function xaxis2angle(x: number, y: number): number {
  return (((v: number) => v * 180 / Math.PI)(Math.atan2(y, x)) * (-1));
}

export function yaxis2angle(x: number, y: number): number {
  let angle = (((v: number) => v * 180 / Math.PI)(Math.atan2(y, x)) - 90);
  if ((angle < (-180))) {
    angle += 360;
  } else if ((angle > 180)) {
    angle -= 360;
  }
  return angle;
}

export function getGridNorth(ifcFile: ifcopenshell.File): number {
  const parameters = getHelmertTransformationParameters(ifcFile);
  if (!(parameters)) {
    return 0;
  }
  return xaxis2angle(parameters.xaa, parameters.xao);
}

export function getTrueNorth(ifcFile: ifcopenshell.File): number {
  try {
    for (const context of ifcFile.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
      if (context.TrueNorth) {
        return yaxis2angle(...(context.TrueNorth.DirectionRatios.slice(0, 2) as [any, any]));
      }
    }
  } catch (error) {
    return 0;
  }
  return 0;
}

export function angle2xaxis(angle: number): [number, number] {
  const angleRad = ((v: number) => v * Math.PI / 180)(angle);
  const x = Math.cos(angleRad);
  const y = (-Math.sin(angleRad));
  return [x, y];
}

export function angle2yaxis(angle: number): [number, number] {
  const angleRad = ((v: number) => v * Math.PI / 180)(angle);
  const x = (-Math.sin(angleRad));
  const y = Math.cos(angleRad);
  return [x, y];
}

export function getWcs(ifcFile: ifcopenshell.File): MatrixType | null {
  let wcs = null;
  for (const context of ifcFile.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
    wcs = context.WorldCoordinateSystem;
    if ((context.ContextType === "Model")) {
      break;
    }
  }
  if (wcs) {
    return util_placement.getPlacement({ placement: wcs });
  }
  return null;
}
