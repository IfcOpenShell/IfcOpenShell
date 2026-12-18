// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_railing_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as tupleKeys from "../../helpers/collections.js";
import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export type TERMINAL_TYPE = "180" | "TO_END_POST" | "TO_WALL" | "TO_FLOOR" | "TO_END_POST_AND_FLOOR" | "NONE";

export const TERMINAL_RADIUS_MM: any = 150;

export const HANDRAIL_FILLET_RADIUS_MM: any = 100;

export const SUPPORT_ARC_RADIUS_MM: any = 10;

export const SUPPORT_DISK_DEPTH_MM: any = 20;

export const DEFAULT_SUPPORT_SPACING_MM: any = 1000;

export const DEFAULT_RAILING_DIAMETER_MM: any = 50;

export const DEFAULT_CLEAR_WIDTH_MM: any = 40;

export const DEFAULT_HEIGHT_MM: any = 1000;

export class RailingSupport {
  [key: string]: any;
  arc_polyline: np.NDArray;
  arc_radius: number;
  disk_position: np.NDArray;
  disk_radius: number;
  disk_depth: number;
  disk_z_rotation: number;

  constructor(arcPolyline: np.NDArray, arcRadius: number, diskPosition: np.NDArray, diskRadius: number, diskDepth: number, diskZRotation: number, options: { } = {}) {
    this.arc_polyline = arcPolyline;
    this.arc_radius = arcRadius;
    this.disk_position = diskPosition;
    this.disk_radius = diskRadius;
    this.disk_depth = diskDepth;
    this.disk_z_rotation = diskZRotation;
  }

  /** Python `RailingSupport(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): RailingSupport {
    return new RailingSupport(kwargs["arc_polyline"], kwargs["arc_radius"], kwargs["disk_position"], kwargs["disk_radius"], kwargs["disk_depth"], kwargs["disk_z_rotation"], { });
  }
  
}

export class WallMountedHandrailGeometry {
  [key: string]: any;
  handrail_polyline: np.NDArray;
  handrail_arc_point_indices: Array<number>;
  handrail_radius: number;
  supports: Array<RailingSupport>;

  constructor(handrailPolyline: np.NDArray, handrailArcPointIndices: Array<number>, handrailRadius: number, options: { supports?: Array<RailingSupport>; } = {}) {
    this.handrail_polyline = handrailPolyline;
    this.handrail_arc_point_indices = handrailArcPointIndices;
    this.handrail_radius = handrailRadius;
    this.supports = "supports" in options ? options.supports! : [];
  }

  /** Python `WallMountedHandrailGeometry(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): WallMountedHandrailGeometry {
    return new WallMountedHandrailGeometry(kwargs["handrail_polyline"], kwargs["handrail_arc_point_indices"], kwargs["handrail_radius"], { ...("supports" in kwargs ? { supports: kwargs["supports"] } : {}), });
  }
  
}

export const _Z_DOWN: any = util_shape_builder.V(0, 0, (-1));

export const _ARC_MIDDLE_POINT_COS: any = Math.sin(((v: number) => v * Math.PI / 180)(45));

export class _RailingDims {
  [key: string]: any;
  railing_radius: number;
  height_below_handrail: number;
  terminal_radius: number;
  fillet_radius: number;
  support_spacing: number;
  support_length: number;
  support_arc_radius: number;
  support_disk_radius: number;
  support_disk_depth: number;
  clear_width: number;
  cap_type: string;

  constructor(railingRadius: number, heightBelowHandrail: number, terminalRadius: number, filletRadius: number, supportSpacing: number, supportLength: number, supportArcRadius: number, supportDiskRadius: number, supportDiskDepth: number, clearWidth: number, capType: string, options: { } = {}) {
    this.railing_radius = railingRadius;
    this.height_below_handrail = heightBelowHandrail;
    this.terminal_radius = terminalRadius;
    this.fillet_radius = filletRadius;
    this.support_spacing = supportSpacing;
    this.support_length = supportLength;
    this.support_arc_radius = supportArcRadius;
    this.support_disk_radius = supportDiskRadius;
    this.support_disk_depth = supportDiskDepth;
    this.clear_width = clearWidth;
    this.cap_type = capType;
  }

  /** Python `_RailingDims(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): _RailingDims {
    return new _RailingDims(kwargs["railing_radius"], kwargs["height_below_handrail"], kwargs["terminal_radius"], kwargs["fillet_radius"], kwargs["support_spacing"], kwargs["support_length"], kwargs["support_arc_radius"], kwargs["support_disk_radius"], kwargs["support_disk_depth"], kwargs["clear_width"], kwargs["cap_type"], { });
  }
  
}

export function _collinear(d0: np.NDArray, d1: np.NDArray): boolean {
  return ((np.linalg.norm(np.cross(d0, d1)) as number) < util_shape_builder.PRECISION);
}

export function _getFilletPoints(v0: np.NDArray, v1: np.NDArray, v2: np.NDArray, radius: number): Array<np.NDArray> {
  const dir1 = util_shape_builder.npNormalized(np.subtract(v0, v1));
  const dir2 = util_shape_builder.npNormalized(np.subtract(v2, v1));
  const edgeAngle = util_shape_builder.npAngle(dir1, dir2);
  const slideDistance = (radius / Math.tan((edgeAngle / 2)));
  const filletV1co = np.add(v1, np.multiply(dir1, slideDistance));
  const filletV2co = np.add(v1, np.multiply(dir2, slideDistance));
  const normal = util_shape_builder.npNormal([v0, v1, v2]);
  const center = util_shape_builder.npIntersectLineLine(filletV1co, np.add(filletV1co, np.cross(normal, dir1)), filletV2co, np.add(filletV2co, np.cross(normal, dir2)))[0];
  const dir_ = util_shape_builder.npNormalized(np.subtract(util_shape_builder.npLerp(filletV1co, filletV2co, 0.5), center));
  const midpointco = np.add(center, np.multiply(dir_, radius));
  return [filletV1co, midpointco, filletV2co];
}

export function _makeSupport(point: np.NDArray, railingDirection: np.NDArray, dims: _RailingDims): RailingSupport {
  let supportPoints: any;
  let orthoDir = np.multiply(railingDirection.iindex(np.asarray(util_shape_builder.NP_YX)), np.asarray([1, (-1)]));
  orthoDir = util_shape_builder.npNormalized(util_shape_builder.npTo3d(orthoDir));
  const arcCenter = np.add(point, np.multiply(orthoDir, dims.support_length));
  supportPoints = util_shape_builder.V([point, np.add(np.subtract(arcCenter, np.multiply(np.multiply(orthoDir, dims.support_length), Math.cos((Math.PI / 4)))), np.multiply(np.multiply(_Z_DOWN, dims.support_length), Math.sin((Math.PI / 4)))), np.add(arcCenter, np.multiply(_Z_DOWN, dims.support_length))]);
  const angle = util_shape_builder.npAngleSigned([0, 1], orthoDir.slice(util_shape_builder.NP_XY));
  return new RailingSupport(supportPoints, dims.support_arc_radius, supportPoints.slice("-1"), dims.support_disk_radius, dims.support_disk_depth, angle);
}

export function _addArcsOnTurningPoints(basePoints: np.NDArray, dims: _RailingDims, loopedPath: boolean): [np.NDArray, Array<np.NDArray>] {
  let arcPoints: any, filletPoints: any, outputPoints: any;
  arcPoints = [];
  if ((basePoints.shape[0] < 3)) {
    return [basePoints, arcPoints];
  }
  outputPoints = Array.from<any>((basePoints.slice(":1") as Iterable<np.NDArray>));
  let prevDir = util_shape_builder.npNormalized(np.subtract(basePoints.slice("1"), basePoints.slice("0")));
  let i = 1;
  while ((i < (basePoints.shape[0] - 1))) {
    const curDir = util_shape_builder.npNormalized(np.subtract(basePoints.slice(`${(i + 1)}`), basePoints.slice(`${i}`)));
    const curDirIsNan = (np.any(np.isnan(curDir)) as boolean);
    if ((curDirIsNan || _collinear(curDir, prevDir))) {
      outputPoints.push(basePoints.slice(`${i}`));
    } else {
      try {
        filletPoints = _getFilletPoints(basePoints.slice(`${(i - 1)}`), basePoints.slice(`${i}`), basePoints.slice(`${(i + 1)}`), dims.fillet_radius);
      } catch (error) {
        filletPoints = null;
      }
      if (((filletPoints != null) && Array.from<any>(filletPoints).map((fp: any) => (((np.any(np.isnan(fp)) as boolean) || (np.any(np.isinf(fp)) as boolean)))).some(Boolean))) {
        filletPoints = null;
      }
      if ((filletPoints == null)) {
        outputPoints.push(basePoints.slice(`${i}`));
      } else {
        outputPoints.push(...(filletPoints as any));
        arcPoints.push(filletPoints[1]);
      }
    }
    if (!(curDirIsNan)) {
      prevDir = curDir;
    }
    i = (i + 1);
  }
  if (loopedPath) {
    outputPoints[0] = outputPoints.at(-1);
  } else {
    outputPoints.push(basePoints.slice("-1"));
  }
  return [util_shape_builder.V(outputPoints), arcPoints];
}

export function _collectSupports(coords: np.NDArray, manualSupports: boolean, dims: _RailingDims): Array<RailingSupport> {
  let i: any, length: any, nSupports: any, simplifiedCoords: any, supportI: any, supportOffset: any, supports: any, v0: any, v1: any;
  supports = [];
  simplifiedCoords = [coords.slice("0")];
  let prevDir = util_shape_builder.npNormalized(np.subtract(coords.slice("1"), coords.slice("0")));
  for (i of Array.from({length: (coords.shape[0] - 1) - 1}, (_, i) => 1 + i)) {
    const curDir = util_shape_builder.npNormalized(np.subtract(coords.slice(`${(i + 1)}`), coords.slice(`${i}`)));
    if (!(_collinear(curDir, prevDir))) {
      simplifiedCoords.push(coords.slice(`${i}`));
      prevDir = curDir;
    } else if (manualSupports) {
      supports.push(_makeSupport(coords.slice(`${i}`), curDir, dims));
    }
  }
  simplifiedCoords.push(coords.slice("-1"));
  if (manualSupports) {
    return supports;
  }
  for (i = 0; i < (simplifiedCoords.length - 1); i++) {
    [v0, v1] = simplifiedCoords.slice(i, (i + 2));
    const edge = np.subtract(v1, v0);
    length = (np.linalg.norm(edge) as number);
    const edgeDir = util_shape_builder.npNormalized(edge);
    [nSupports, supportOffset] = ((a: number, b: number) => [Math.floor(a / b), a - Math.floor(a / b) * b])(length, dims.support_spacing);
    nSupports = (Math.trunc(Number(nSupports)) + 1);
    supportOffset /= 2;
    const startPosition = np.add(v0, np.multiply(np.asarray(supportOffset), edgeDir));
    for (supportI = 0; supportI < nSupports; supportI++) {
      const supportPosition = np.add(startPosition, np.multiply(np.asarray((supportI * dims.support_spacing)), edgeDir));
      supports.push(_makeSupport(supportPosition, edge, dims));
    }
  }
  return supports;
}

export type _CapBuilder = any;

export function _cap180(railingCoordsForCap: np.NDArray, startPoint: np.NDArray, capDir: np.NDArray, orthoDir: np.NDArray, localZDown: np.NDArray, dims: _RailingDims): [Array<np.NDArray>, Array<np.NDArray>] {
  const arcPoint = np.add(np.add(startPoint, np.multiply(capDir, dims.terminal_radius)), np.multiply(np.asarray(dims.terminal_radius), localZDown));
  const capCoords = [arcPoint, np.add(startPoint, np.multiply(np.asarray((dims.terminal_radius * 2)), localZDown))];
  return [capCoords, [arcPoint]];
}

export function _capToEndPost(railingCoordsForCap: np.NDArray, startPoint: np.NDArray, capDir: np.NDArray, orthoDir: np.NDArray, localZDown: np.NDArray, dims: _RailingDims): [Array<np.NDArray>, Array<np.NDArray>] {
  const arcPoint = np.add(np.add(startPoint, np.multiply(capDir, dims.terminal_radius)), np.multiply(np.asarray(dims.terminal_radius), localZDown));
  const endPoint = railingCoordsForCap.slice("-2").copy();
  endPoint.set([util_shape_builder.NP_Z], (endPoint.get([util_shape_builder.NP_Z]) as number) - (dims.terminal_radius * 2));
  const capCoords = [arcPoint, np.add(startPoint, np.multiply(np.asarray((dims.terminal_radius * 2)), localZDown)), endPoint];
  return [capCoords, [arcPoint]];
}

export function _capToWall(railingCoordsForCap: np.NDArray, startPoint: np.NDArray, capDir: np.NDArray, orthoDir: np.NDArray, localZDown: np.NDArray, dims: _RailingDims): [Array<np.NDArray>, Array<np.NDArray>] {
  const arcPoint = np.add(np.add(startPoint, np.multiply(np.multiply(capDir, dims.clear_width), _ARC_MIDDLE_POINT_COS)), np.multiply(np.multiply(orthoDir, dims.clear_width), (1 - _ARC_MIDDLE_POINT_COS)));
  const capCoords = [arcPoint, np.add(np.add(startPoint, np.multiply(orthoDir, dims.clear_width)), np.multiply(capDir, dims.clear_width))];
  return [capCoords, [arcPoint]];
}

export function _capToFloor(railingCoordsForCap: np.NDArray, startPoint: np.NDArray, capDir: np.NDArray, orthoDir: np.NDArray, localZDown: np.NDArray, dims: _RailingDims): [Array<np.NDArray>, Array<np.NDArray>] {
  const arcPoint = np.add(np.add(startPoint, np.multiply(np.multiply(capDir, dims.terminal_radius), _ARC_MIDDLE_POINT_COS)), np.multiply(np.multiply(_Z_DOWN, dims.terminal_radius), (1 - _ARC_MIDDLE_POINT_COS)));
  const arcEnd = np.add(np.add(startPoint, np.multiply(capDir, dims.terminal_radius)), np.multiply(np.asarray(dims.terminal_radius), _Z_DOWN));
  const capCoords = [arcPoint, arcEnd, np.add(arcEnd, np.multiply(_Z_DOWN, (dims.height_below_handrail - dims.terminal_radius)))];
  return [capCoords, [arcPoint]];
}

export function _capToEndPostAndFloor(railingCoordsForCap: np.NDArray, startPoint: np.NDArray, capDir: np.NDArray, orthoDir: np.NDArray, localZDown: np.NDArray, dims: _RailingDims): [Array<np.NDArray>, Array<np.NDArray>] {
  const firstArcEnd = np.add(np.add(startPoint, np.multiply(capDir, dims.terminal_radius)), np.multiply(np.asarray(dims.terminal_radius), localZDown));
  const firstArcCoords = _getFilletPoints(startPoint, np.add(startPoint, np.multiply(capDir, dims.terminal_radius)), firstArcEnd, dims.terminal_radius);
  const endPoint = railingCoordsForCap.slice("-2").copy();
  endPoint.set([util_shape_builder.NP_Z], (endPoint.get([util_shape_builder.NP_Z]) as number) - dims.height_below_handrail);
  const secondArcCoords = _getFilletPoints(firstArcEnd, np.add(firstArcEnd, np.multiply(localZDown, dims.terminal_radius)), endPoint, dims.terminal_radius);
  const capCoords = [...[...[...[startPoint], ...firstArcCoords], ...secondArcCoords], ...[endPoint]];
  return [capCoords, [firstArcCoords[1], secondArcCoords[1]]];
}

export const _CAP_BUILDERS: Partial<Record<TERMINAL_TYPE, _CapBuilder>> = ({ "180": _cap180, "TO_END_POST": _capToEndPost, "TO_WALL": _capToWall, "TO_FLOOR": _capToFloor, "TO_END_POST_AND_FLOOR": _capToEndPostAndFloor });

export function _addCap(railingCoords: any, arcPointsList: Array<np.NDArray>, start: boolean, dims: _RailingDims): [np.NDArray, Array<np.NDArray>] {
  let capCoords: any, newArcPoints: any, startPoint: any;
  if ((dims.cap_type === "NONE")) {
    return [railingCoords, arcPointsList];
  }
  const railingCoordsForCap = (start ? railingCoords.slice("::-1") : railingCoords);
  arcPointsList = (start ? ((items: any, step: number): any => { const list = Array.from<any>(items); const ordered = step > 0 ? list : list.reverse(); const kept = ordered.filter((_: any, i: number) => i % Math.abs(step) === 0); return typeof items === "string" ? kept.join("") : kept; })(arcPointsList, (-1)) : arcPointsList);
  startPoint = railingCoordsForCap.slice("-1");
  const capDir = util_shape_builder.npNormalized(np.subtract(railingCoordsForCap.slice("-1"), railingCoordsForCap.slice("-2")));
  let orthoDir = util_shape_builder.npNormalized(util_shape_builder.npTo3d(np.multiply(capDir.iindex(np.asarray(util_shape_builder.NP_YX)), np.asarray([1, (-1)]))));
  const localZDown = np.cross(capDir, orthoDir);
  if (start) {
    orthoDir = np.negative(orthoDir);
  }
  [capCoords, newArcPoints] = _CAP_BUILDERS[dims.cap_type](railingCoordsForCap, startPoint, capDir, orthoDir, localZDown, dims);
  arcPointsList.push(...(newArcPoints as any));
  railingCoords = np.vstack([railingCoordsForCap, np.stack(Array.from<any, any>(capCoords, (row: any) => np.asarray(row)))]);
  if (start) {
    railingCoords = railingCoords.slice("::-1");
    arcPointsList = ((items: any, step: number): any => { const list = Array.from<any>(items); const ordered = step > 0 ? list : list.reverse(); const kept = ordered.filter((_: any, i: number) => i % Math.abs(step) === 0); return typeof items === "string" ? kept.join("") : kept; })(arcPointsList, (-1));
  }
  return [railingCoords, arcPointsList];
}

export function _getArcIndices(points: np.NDArray, arcPts: Array<np.NDArray>): Array<number> {
  let i: any, point: any;
  let points_ = points.copy();
  const arcIndices = [];
  let iBase = 0;
  for (const arcPoint of arcPts) {
    loop449: {
      for ([i, point] of Array.from<any>((points_ as Iterable<np.NDArray>)).entries()) {
        if (np.allclose(arcPoint, point)) {
          const currentIndex = (i + iBase);
          arcIndices.push(currentIndex);
          iBase = (currentIndex + 1);
          break loop449;
        }
      }
      throw new Error(`Arc point '${arcPoint}' is not present in points:
      ${points_}
      Full points data:
      ${points}`);
    }
    points_ = points_.slice(`${(i + 1)}:`);
  }
  return arcIndices;
}

export function computeWallMountedHandrailGeometry(options: { railingPath?: Array<any> | np.NDArray; supportSpacing?: number; railingDiameter?: number; clearWidth?: number; height?: number; useManualSupports?: boolean; terminalType?: string; loopedPath?: boolean; unitScale?: number; } = {}): WallMountedHandrailGeometry {
  let { railingPath, supportSpacing, railingDiameter, clearWidth, height, useManualSupports = false, terminalType = "180", loopedPath = false, unitScale = 1.0, } = options;
  let arcPoints: any, railingCoords: any;
  const railingRadius = (railingDiameter / 2);
  const heightBelowHandrail = (height - railingRadius);
  railingCoords = np.subtract(np.stack(Array.from<any, any>(railingPath, (row: any) => np.asarray(row))), np.multiply(_Z_DOWN, railingRadius));
  const dims = new _RailingDims(railingRadius, heightBelowHandrail, (util_unit.mmToM(TERMINAL_RADIUS_MM) / unitScale), (util_unit.mmToM(HANDRAIL_FILLET_RADIUS_MM) / unitScale), supportSpacing, (clearWidth + railingRadius), (util_unit.mmToM(SUPPORT_ARC_RADIUS_MM) / unitScale), railingRadius, (util_unit.mmToM(SUPPORT_DISK_DEPTH_MM) / unitScale), clearWidth, terminalType);
  if (loopedPath) {
    railingCoords = np.vstack([railingCoords, railingCoords.slice(":2")]);
  }
  const supports = _collectSupports(railingCoords, useManualSupports, dims);
  [railingCoords, arcPoints] = _addArcsOnTurningPoints(railingCoords, dims, loopedPath);
  if (!(loopedPath)) {
    [railingCoords, arcPoints] = _addCap(railingCoords, arcPoints, true, dims);
    [railingCoords, arcPoints] = _addCap(railingCoords, arcPoints, false, dims);
  }
  return new WallMountedHandrailGeometry(railingCoords, _getArcIndices(railingCoords, arcPoints), railingRadius, { supports });
}

export function _resolveDefaultMm(value: number | null, defaultMm: number, unitScale: number): number {
  if ((value != null)) {
    return value;
  }
  return (util_unit.mmToM(defaultMm) / unitScale);
}

export function addRailingRepresentation(file: ifcopenshell.File, options: { context?: ifcopenshell.EntityInstance; railingPath?: Array<any> | np.NDArray; useManualSupports?: boolean; supportSpacing?: number | null; railingDiameter?: number | null; clearWidth?: number | null; terminalType?: string; height?: number | null; loopedPath?: boolean; unitScale?: number | null; } = {}): ifcopenshell.EntityInstance {
  let { context, railingPath, useManualSupports = false, supportSpacing = null, railingDiameter = null, clearWidth = null, terminalType = "180", height = null, loopedPath = false, unitScale = null, } = options;
  let items3d: any;
  if ((unitScale == null)) {
    unitScale = util_unit.calculateUnitScale(file);
  }
  if ((railingPath == null)) {
    railingPath = ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a / b : np.divide(np.asarray(a), b))(util_shape_builder.V([[0, 0, 1], [1, 0, 1], [2, 0, 1]]), unitScale);
  }
  supportSpacing = _resolveDefaultMm(supportSpacing, DEFAULT_SUPPORT_SPACING_MM, unitScale);
  railingDiameter = _resolveDefaultMm(railingDiameter, DEFAULT_RAILING_DIAMETER_MM, unitScale);
  clearWidth = _resolveDefaultMm(clearWidth, DEFAULT_CLEAR_WIDTH_MM, unitScale);
  height = _resolveDefaultMm(height, DEFAULT_HEIGHT_MM, unitScale);
  const geometry = computeWallMountedHandrailGeometry({ railingPath, supportSpacing, railingDiameter, clearWidth, height, useManualSupports, terminalType, loopedPath, unitScale });
  const builder = new util_shape_builder.ShapeBuilder(file);
  items3d = [];
  for (const support of geometry.supports) {
    const supportPolyline = builder.polyline(support.arc_polyline, { closed: false, arcPoints: [1] });
    items3d.push(builder.createSweptDiskSolid(supportPolyline, support.arc_radius));
    const diskCircle = builder.circle({ radius: support.disk_radius });
    const yExtrusionKwargs = builder.rotateExtrusionKwargsByZ(builder.extrudeKwargs("Y"), support.disk_z_rotation);
    items3d.push(builder.extrude(diskCircle, { magnitude: support.disk_depth, position: support.disk_position, ...{ ...tupleKeys.keywords(yExtrusionKwargs, []) } }));
  }
  const railingPathEntity = builder.polyline(geometry.handrail_polyline, { closed: false, arcPoints: geometry.handrail_arc_point_indices });
  items3d.push(builder.createSweptDiskSolid(railingPathEntity, geometry.handrail_radius));
  return builder.getRepresentation(context, items3d);
}
