// Transpiled from src/ifcopenshell-python/ifcopenshell/util/shape.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as tupleKeys from "../helpers/collections.js";
import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_element from "../util/element.js";
import * as util_placement from "../util/placement.js";
import * as util_representation from "../util/representation.js";

export type AXIS_LITERAL = "X" | "Y" | "Z";

export type VECTOR_3D = [number, number, number];

export type MatrixType = np.NDArray;

export type VectorArray = np.NDArray;

export type CoordinatesArray = np.NDArray;

export type IndicesArray = np.NDArray;

export type IdsArray = np.NDArray;

export const tol: any = 1e-06;

export function isX(value: number, x: number, options: { tolerance?: number | null; } = {}): boolean {
  let { tolerance = null, } = options;
  if ((tolerance == null)) {
    tolerance = tol;
  }
  return (Math.abs((x - value)) < tolerance);
}

export function getVolume(geometry: any): number {
  let v123: any, v132: any, v213: any, v231: any, v312: any, v321: any;
  function signedTriangleVolume(p1: Array<number>, p2: Array<number>, p3: Array<number>): number {
    const v321 = ((p3[0] * p2[1]) * p1[2]);
    const v231 = ((p2[0] * p3[1]) * p1[2]);
    const v312 = ((p3[0] * p1[1]) * p2[2]);
    const v132 = ((p1[0] * p3[1]) * p2[2]);
    const v213 = ((p2[0] * p1[1]) * p3[2]);
    const v123 = ((p1[0] * p2[1]) * p3[2]);
    return ((1.0 / 6.0) * ((((((-v321) + v231) + v312) - v132) - v213) + v123));
  }

  const verts = geometry.verts();
  const faces = geometry.faces();
  const groupedVerts = ((start: number, stop: number, step: number) => Array.from({ length: Math.max(0, Math.ceil((stop - start) / step)) }, (_, i) => start + i * step))(0, verts.length, 3).map((i: any) => ([verts[i], verts[(i + 1)], verts[(i + 2)]]));
  const volumes = ((start: number, stop: number, step: number) => Array.from({ length: Math.max(0, Math.ceil((stop - start) / step)) }, (_, i) => start + i * step))(0, faces.length, 3).map((i: any) => (signedTriangleVolume(groupedVerts[faces[i]], groupedVerts[faces[(i + 1)]], groupedVerts[faces[(i + 2)]])));
  return Math.abs(Array.from<any>(volumes).reduce((a: any, b: any) => a + b, 0));
}

export function getX(geometry: any): number {
  const vertsFlat = getVertices(geometry).ravel();
  return ((np.max(vertsFlat.slice("0::3")) as number) - (np.min(vertsFlat.slice("0::3")) as number));
}

export function getY(geometry: any): number {
  const vertsFlat = getVertices(geometry).ravel();
  return ((np.max(vertsFlat.slice("1::3")) as number) - (np.min(vertsFlat.slice("1::3")) as number));
}

export function getZ(geometry: any): number {
  const vertsFlat = getVertices(geometry).ravel();
  return ((np.max(vertsFlat.slice("2::3")) as number) - (np.min(vertsFlat.slice("2::3")) as number));
}

export function getMaxXy(geometry: any): number {
  return Math.max(getX(geometry), getY(geometry));
}

export function getMaxXyz(geometry: any): number {
  return Math.max(getX(geometry), getY(geometry), getZ(geometry));
}

export function getMinXyz(geometry: any): number {
  return Math.min(getX(geometry), getY(geometry), getZ(geometry));
}

export function getShapeMatrix(shape: any): MatrixType {
  return np.frombuffer(shape.transformationBuffer(), "float64").reshape([4, 4]).T;
}

export function getBboxCentroid(geometry: any): VectorArray {
  const verticesArray = getVertices(geometry);
  return np.divide(np.add((np.min(verticesArray, 0) as np.NDArray), (np.max(verticesArray, 0) as np.NDArray)), 2);
}

export function getVertCentroid(geometry: any): VectorArray {
  return (np.mean(getVertices(geometry), 0) as np.NDArray);
}

export function getElementBboxCentroid(element: ifcopenshell.EntityInstance, geometry: any, options: { isSi?: boolean; } = {}): VectorArray {
  let { isSi = true, } = options;
  const centroid = getBboxCentroid(geometry);
  if ((!(element.ObjectPlacement) || !(element.ObjectPlacement.isA("IfcLocalPlacement")))) {
    return centroid.copy();
  }
  const mat = util_placement.getPlacement({ placement: element.ObjectPlacement, shouldReturnSi: isSi });
  return np.matmul(mat, ndarray.asarray([...centroid, 1.0])).slice("0:3");
}

export function getShapeBboxCentroid(shape: any, geometry: any): VectorArray {
  const centroid = getBboxCentroid(geometry);
  return np.matmul(getShapeMatrix(shape), ndarray.asarray([...centroid, 1.0])).slice("0:3");
}

export function getVertices(geometry: any, options: { is2d?: boolean; } = {}): CoordinatesArray {
  let { is2d = false, } = options;
  if (is2d) {
    return np.frombuffer(geometry.vertsBuffer(), "float64").reshape((-1), 3).slice(":", ":2");
  }
  return np.frombuffer(geometry.vertsBuffer(), "float64").reshape((-1), 3);
}

export function getEdges(geometry: any): IndicesArray {
  return np.frombuffer(geometry.edgesBuffer(), "int32").reshape((-1), 2);
}

export function getFaces(geometry: any): IndicesArray {
  return np.frombuffer(geometry.facesBuffer(), "int32").reshape((-1), 3);
}

export function getMaterialColors(geometry: any): CoordinatesArray {
  return np.frombuffer(geometry.colors_buffer, "float64").reshape((-1), 4);
}

export function getNormals(geometry: any): CoordinatesArray {
  return np.frombuffer(geometry.normalsBuffer(), "float64").reshape((-1), 3);
}

export function getShapeMaterialStyles(geometry: any): Array<any> {
  return geometry.materials;
}

export function getFacesMaterialStyleIds(geometry: any): IdsArray {
  return np.frombuffer(geometry.materialIdsBuffer(), "int32");
}

export function getFacesRepresentationItemIds(geometry: any): IdsArray {
  return np.frombuffer(geometry.itemIdsBuffer(), "int32");
}

export function getEdgesRepresentationItemIds(geometry: any): IdsArray {
  return np.frombuffer(geometry.edgesItemIdsBuffer(), "int32");
}

export function getShapeVertices(shape: any, geometry: any): CoordinatesArray {
  const verts = getVertices(geometry);
  const mat = getShapeMatrix(shape);
  return np.delete(np.matmul(mat, np.hstack([verts, (np.ones([verts.shape[0], 1]) as np.NDArray)]).T).T, (-1), 1);
}

export function getElementVertices(element: ifcopenshell.EntityInstance, geometry: any, options: { isSi?: boolean; } = {}): CoordinatesArray {
  let { isSi = true, } = options;
  const verts = getVertices(geometry);
  if ((!(element.ObjectPlacement) || !(element.ObjectPlacement.isA("IfcLocalPlacement")))) {
    return verts;
  }
  const mat = util_placement.getPlacement({ placement: element.ObjectPlacement, shouldReturnSi: isSi });
  return np.delete(np.matmul(mat, np.hstack([verts, (np.ones([verts.shape[0], 1]) as np.NDArray)]).T).T, (-1), 1);
}

export function getBottomElevation(geometry: any): number {
  const vertsFlat = getVertices(geometry).ravel();
  return (np.min(vertsFlat.slice("2::3")) as number);
}

export function getTopElevation(geometry: any): number {
  const vertsFlat = getVertices(geometry).ravel();
  return (np.max(vertsFlat.slice("2::3")) as number);
}

export function getShapeBottomElevation(shape: any, geometry: any): number {
  return Math.min(...Array.from<any>((getShapeVertices(shape, geometry) as Iterable<np.NDArray>)).map((v: any) => ((v.get([2]) as number))));
}

export function getShapeTopElevation(shape: any, geometry: any): number {
  return Math.max(...Array.from<any>((getShapeVertices(shape, geometry) as Iterable<np.NDArray>)).map((v: any) => ((v.get([2]) as number))));
}

export function getElementBottomElevation(element: ifcopenshell.EntityInstance, geometry: any, options: { isSi?: boolean; } = {}): number {
  let { isSi = true, } = options;
  return Math.min(...Array.from<any>((getElementVertices(element, geometry, { isSi }) as Iterable<np.NDArray>)).map((v: any) => ((v.get([2]) as number))));
}

export function getElementTopElevation(element: ifcopenshell.EntityInstance, geometry: any, options: { isSi?: boolean; } = {}): number {
  let { isSi = true, } = options;
  return Math.max(...Array.from<any>((getElementVertices(element, geometry, { isSi }) as Iterable<np.NDArray>)).map((v: any) => ((v.get([2]) as number))));
}

export function getBbox(vertices: CoordinatesArray): [VectorArray, VectorArray] {
  return [(np.min(vertices, 0) as np.NDArray), (np.max(vertices, 0) as np.NDArray)];
}

export function getAreaVf(vertices: CoordinatesArray, faces: IndicesArray): number {
  const v1 = np.subtract(vertices.iindex(faces.slice(":", "1")), vertices.iindex(faces.slice(":", "0")));
  const v2 = np.subtract(vertices.iindex(faces.slice(":", "2")), vertices.iindex(faces.slice(":", "0")));
  const triangleNormals = np.cross(v1, v2);
  const triangleAreas = np.divide((np.linalg.norm(triangleNormals, undefined, 1) as np.NDArray), 2);
  const meshArea = (np.sum(triangleAreas) as number);
  return meshArea;
}

export function getArea(geometry: any): number {
  const vertices = getVertices(geometry);
  const faces = getFaces(geometry);
  return getAreaVf(vertices, faces);
}

export function getSideArea(geometry: any, options: { axis?: string; direction?: any; angle?: number; } = {}): number {
  let { axis = "Y", direction = null, angle = 90.0, } = options;
  let unitDirection: any;
  if ((direction == null)) {
    direction = ({ "X": [1.0, 0.0, 0.0] as [number, number, number], "Y": [0.0, 1.0, 0.0] as [number, number, number], "Z": [0.0, 0.0, 1.0] as [number, number, number] })[axis];
  }
  const vertices = getVertices(geometry);
  const faces = getFaces(geometry);
  const v1 = np.subtract(vertices.iindex(faces.slice(":", "1")), vertices.iindex(faces.slice(":", "0")));
  const v2 = np.subtract(vertices.iindex(faces.slice(":", "2")), vertices.iindex(faces.slice(":", "0")));
  let triangleNormals = np.cross(v1, v2);
  triangleNormals = np.divide(triangleNormals, (np.linalg.norm(triangleNormals, undefined, 1) as np.NDArray).slice(":", "newaxis"));
  unitDirection = np.divide(np.asarray(direction), (np.linalg.norm(np.asarray(direction)) as number));
  const normalTol = 0.01;
  const acceptableDot = (Math.cos(((v: number) => v * Math.PI / 180)(angle)) + normalTol);
  const dotProducts = (np.dot(triangleNormals, unitDirection) as np.NDArray);
  const filteredFaceIndices = np.where(np.greater(dotProducts, acceptableDot))[0];
  const filteredFaces = faces.iindex(filteredFaceIndices);
  return getAreaVf(vertices, filteredFaces);
}

export function getMaxSideArea(geometry: any): number {
  return Math.max(getSideArea(geometry, { axis: "X" }), getSideArea(geometry, { axis: "Y" }), getSideArea(geometry, { axis: "Z" }));
}

export function getTopArea(geometry: any): number {
  return getSideArea(geometry, { axis: "Z", angle: 45 });
}

export function getFootprintArea(..._args: any[]): any {
  throw new Error("Unsupported Python in get_footprint_area: No rules rule at line 634: uses module shapely");
}


export function getOuterSurfaceArea(geometry: any): number {
  const vertices = getVertices(geometry);
  const faces = getFaces(geometry);
  const v1 = np.subtract(vertices.iindex(faces.slice(":", "1")), vertices.iindex(faces.slice(":", "0")));
  const v2 = np.subtract(vertices.iindex(faces.slice(":", "2")), vertices.iindex(faces.slice(":", "0")));
  let triangleNormals = np.cross(v1, v2);
  triangleNormals = np.divide(triangleNormals, (np.linalg.norm(triangleNormals, undefined, 1) as np.NDArray).slice(":", "newaxis"));
  const filteredFaceIndices = np.where(np.less(np.abs(triangleNormals.slice(":", "2")), tol))[0];
  const filteredFaces = faces.iindex(filteredFaceIndices);
  return getAreaVf(vertices, filteredFaces);
}

export function getFootprintPerimeter(geometry: any): number {
  let i: any;
  const vertices = getVertices(geometry);
  const faces = getFaces(geometry);
  const v1 = np.subtract(vertices.iindex(faces.slice(":", "1")), vertices.iindex(faces.slice(":", "0")));
  const v2 = np.subtract(vertices.iindex(faces.slice(":", "2")), vertices.iindex(faces.slice(":", "0")));
  let triangleNormals = np.cross(v1, v2);
  triangleNormals = np.divide(triangleNormals, (np.linalg.norm(triangleNormals, undefined, 1) as np.NDArray).slice(":", "newaxis"));
  const negativeZFaceIndices = np.where(np.less(triangleNormals.slice(":", "2"), (-tol)))[0];
  const negativeZFaces = faces.iindex(negativeZFaceIndices);
  const allEdges = new Set<any>();
  const sharedEdges = new Set<any>();
  const perimeter = 0;
  for (const face of (negativeZFaces as Iterable<np.NDArray>)) {
    for (i = 0; i < 3; i++) {
      const edge = [(face.get([i]) as number), (face.get([((i + 1) % 3)]) as number)];
      if ((allEdges.has(tupleKeys.key([edge[1], edge[0]])) || allEdges.has(tupleKeys.key([edge[0], edge[1]])))) {
        sharedEdges.add(tupleKeys.key([edge[0], edge[1]]));
        sharedEdges.add(tupleKeys.key([edge[1], edge[0]]));
      } else {
        allEdges.add(tupleKeys.key(edge));
      }
    }
  }
  return (np.sum(np.asarray(Array.from<any>(((other: Set<any>) => new Set<any>([...allEdges].filter((v: any) => !other.has(v))))(new Set<any>(sharedEdges))).map((e: any) => ((np.linalg.norm(np.subtract(vertices.iindex(ndarray.asarray(e[0])), vertices.iindex(ndarray.asarray(e[1])))) as number))))) as number);
}

export function getProfiles(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const material = util_element.getMaterial(element, { shouldSkipUsage: true });
  if ((material && material.isA("IfcMaterialProfileSet"))) {
    return material.MaterialProfiles.map((mp: any) => (mp.Profile));
  }
  return getExtrusions(element).map((e: any) => (e.SweptArea));
}

export function getExtrusions(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> | null {
  let representation = util_representation.getRepresentation(element, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
  if (!(representation)) {
    return null;
  }
  representation = util_representation.resolveRepresentation(representation);
  const extrusions = [];
  for (let item of representation.Items) {
    while (true) {
      if (item.isA("IfcExtrudedAreaSolid")) {
        extrusions.push(item);
        break;
      } else if (item.isA("IfcBooleanResult")) {
        item = item.FirstOperand;
      } else {
        break;
      }
    }
  }
  return extrusions;
}

export function getBaseExtrusions(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> | null {
  let rep: any;
  if (!((rep = util_representation.getRepresentation(element, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" })))) {
    return null;
  }
  const extrusions = [];
  for (let item of util_representation.resolveRepresentation(rep).Items) {
    while (item.isA("IfcBooleanResult")) {
      item = item.FirstOperand;
    }
    if (item.isA("IfcExtrudedAreaSolid")) {
      extrusions.push(item);
    }
  }
  return extrusions;
}

export function getTotalEdgeLength(geometry: any): number {
  const vertices = getVertices(geometry);
  const edges = vertices.iindex(getEdges(geometry));
  return ((np.linalg.norm(np.subtract(edges.slice(":", "1"), edges.slice(":", "0")), undefined, 1) as np.NDArray).sum() as number);
}

export function _extendLine(start: np.NDArray, end: np.NDArray, distance: number): [np.NDArray, np.NDArray] {
  const direction = np.subtract(end, start);
  const norm = (np.linalg.norm(direction) as number);
  if ((norm === 0)) {
    return [start, end];
  }
  const offset = np.multiply(np.asarray(distance), np.divide(direction, norm));
  return [np.subtract(start, offset), np.add(end, offset)];
}

export function bisectMeshPlaneVf(verts: CoordinatesArray, faces: IndicesArray, planeZ: number, options: { precision?: number; extend?: number; } = {}): any[] {
  let { precision = 3, extend = 0.0, } = options;
  let d0s: any, d1s: any, d2s: any, diff: any, e: any, i: any, m01: any, m12: any, m20: any, mask: any, outside: any, p01: any, p12: any, p20: any, pt: any, pts: any, s: any, t: any, v0s: any, v1s: any, v2s: any;
  if ((faces.shape[0] === 0)) {
    return [];
  }
  const v0 = verts.iindex(faces.slice(":", "0"));
  const v1 = verts.iindex(faces.slice(":", "1"));
  const v2 = verts.iindex(faces.slice(":", "2"));
  const d0 = np.subtract(v0.slice(":", "2"), planeZ);
  const d1 = np.subtract(v1.slice(":", "2"), planeZ);
  const d2 = np.subtract(v2.slice(":", "2"), planeZ);
  outside = np.logical_or(np.greater(np.minimum(np.minimum(d0, d1), d2), 0), np.less(np.maximum(np.maximum(d0, d1), d2), 0));
  const straddle = np.logical_not(outside);
  if (!((np.any(straddle) as boolean))) {
    return [];
  }
  const idx = np.where(straddle)[0];
  [d0s, d1s, d2s] = [d0.iindex(idx), d1.iindex(idx), d2.iindex(idx)];
  [v0s, v1s, v2s] = [v0.iindex(idx), v1.iindex(idx), v2.iindex(idx)];
  function _edgeIntersections(va: CoordinatesArray, vb: CoordinatesArray, da: VectorArray, db: VectorArray): [CoordinatesArray, np.NDArray] {
    const mask = np.less(np.multiply(da, db), 0);
    let diff = np.subtract(da, db);
    diff = np.where(np.equal(diff, 0), 1.0, diff);
    const t = np.where(mask, np.divide(da, diff), 0.0);
    const pts = np.add(va, np.multiply(t.slice(":", "newaxis"), np.subtract(vb, va)));
    return [pts, mask];
  }

  [p01, m01] = _edgeIntersections(v0s, v1s, d0s, d1s);
  [p12, m12] = _edgeIntersections(v1s, v2s, d1s, d2s);
  [p20, m20] = _edgeIntersections(v2s, v0s, d2s, d0s);
  const segments = [];
  for (i = 0; i < idx.shape[0]; i++) {
    const ptsXy = [];
    for ([pt, mask] of ([[p01.slice(`${i}`), (m01.get([i]) as number)], [p12.slice(`${i}`), (m12.get([i]) as number)], [p20.slice(`${i}`), (m20.get([i]) as number)]] as const)) {
      if (mask) {
        ptsXy.push([(Math.round(Number(pt[0]) * 10 ** precision) / 10 ** precision), (Math.round(Number(pt[1]) * 10 ** precision) / 10 ** precision)]);
      }
    }
    if (((ptsXy.length === 2) && !((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(ptsXy[0], ptsXy[1]))) {
      if ((extend > 0)) {
        [s, e] = _extendLine(np.asarray(ptsXy[0]), np.asarray(ptsXy[1]), extend);
        segments.push([s.tolist(), e.tolist()]);
      } else {
        segments.push(ptsXy);
      }
    }
  }
  return segments;
}

export function dissolveFaces(verts: CoordinatesArray, faces: IndicesArray, edges: IndicesArray, options: { mergeCoplanar?: boolean; angleTolerance?: number; } = {}): Array<Array<number>> {
  let { mergeCoplanar = false, angleTolerance = 0.017453292519943295, } = options;
  let boundaryEdges: any, e: any, edgeAdjacency: any, edgeCount: any, edges3: any, f: any, fe: any, internalEdgeToTris: any, ngons: any, px: any, py: any, triIdx: any, triIndices: any, x: any;
  if ((faces.shape[0] === 0)) {
    return [];
  }
  if ((edges.shape[0] === 0)) {
    return Array.from<any>((faces as Iterable<np.NDArray>)).map((f: any) => (Array.from<any>((f as Iterable<number>))));
  }
  const originalEdges = new Set<any>(Array.from<any>((edges as Iterable<np.NDArray>)).map((e: any) => (tupleKeys.frozenset([Math.trunc(Number((e.get([0]) as number))), Math.trunc(Number((e.get([1]) as number)))]))));
  const triEdges = [];
  for (f of (faces as Iterable<np.NDArray>)) {
    triEdges.push([tupleKeys.frozenset([Math.trunc(Number((f.get([0]) as number))), Math.trunc(Number((f.get([1]) as number)))]), tupleKeys.frozenset([Math.trunc(Number((f.get([1]) as number))), Math.trunc(Number((f.get([2]) as number)))]), tupleKeys.frozenset([Math.trunc(Number((f.get([2]) as number))), Math.trunc(Number((f.get([0]) as number)))])]);
  }
  internalEdgeToTris = new Map<any, any>();
  for ([triIdx, edges3] of Array.from<any>(triEdges).entries()) {
    for (e of edges3) {
      if (!originalEdges.has(e)) {
        (internalEdgeToTris.has(e) ? internalEdgeToTris : internalEdgeToTris.set(e, [])).get(e).push(triIdx);
      }
    }
  }
  const parent = Array.from<any>(Array.from({length: faces.shape[0]}, (_, i) => i));
  function find(x: number): number {
    while ((parent[x] !== x)) {
      parent[x] = parent[parent[x]];
      x = parent[x];
    }
    return x;
  }

  function union(x: number, y: number): void {
    let px: any, py: any;
    [px, py] = [find(x), find(y)];
    if ((px !== py)) {
      parent[px] = py;
    }
  }

  for (triIndices of [...internalEdgeToTris.values()]) {
    if ((triIndices.length === 2)) {
      union(triIndices[0], triIndices[1]);
    }
  }
  ngons = new Map<any, any>();
  for (triIdx = 0; triIdx < faces.shape[0]; triIdx++) {
    const root = find(triIdx);
    (ngons.has(root) ? ngons : ngons.set(root, [])).get(root).push(triIdx);
  }
  if (mergeCoplanar) {
    _mergeCoplanarNgons(ngons, faces, verts, triEdges, parent, find, union, angleTolerance);
  }
  const result = [];
  for (triIndices of [...ngons.values()]) {
    const triEdgeSet = new Set<any>();
    edgeCount = new Map<any, any>();
    for (triIdx of triIndices) {
      for (e of triEdges[triIdx]) {
        triEdgeSet.add(e);
        edgeCount.set(e, ((edgeCount.has(e) ? edgeCount.get(e) : 0) + 1));
      }
    }
    if (mergeCoplanar) {
      boundaryEdges = Array.from<any>(triEdgeSet).filter((e: any) => ((edgeCount.has(e) ? edgeCount.get(e) : 0) === 1));
    } else {
      boundaryEdges = Array.from<any>(triEdgeSet).filter((e: any) => originalEdges.has(e));
    }
    if (!(boundaryEdges.length > 0)) {
      result.push(Array.from<any>((faces.slice(`${triIndices[0]}`) as Iterable<number>)));
      continue;
    }
    edgeAdjacency = new Map<any, any>();
    for (e of boundaryEdges) {
      const vList = Array.from<any>(e);
      for (triIdx of triIndices) {
        f = faces.slice(`${triIdx}`);
        const fEdges = [[Math.trunc(Number((f.get([0]) as number))), Math.trunc(Number((f.get([1]) as number)))], [Math.trunc(Number((f.get([1]) as number))), Math.trunc(Number((f.get([2]) as number)))], [Math.trunc(Number((f.get([2]) as number))), Math.trunc(Number((f.get([0]) as number)))]];
        loop967: {
          for (fe of fEdges) {
            if (((a: Set<any>, b: Set<any>) => a.size === b.size && [...a].every(v => b.has(v)))(tupleKeys.frozenset(fe), e)) {
              edgeAdjacency.set(fe[0], fe[1]);
              break loop967;
            }
          }
          continue;
        }
        break;
      }
    }
    if (!((edgeAdjacency?.size ?? 0) > 0)) {
      result.push(Array.from<any>((faces.slice(`${triIndices[0]}`) as Iterable<number>)));
      continue;
    }
    const start = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })([...edgeAdjacency.keys()][Symbol.iterator]().next());
    const polygon = [start];
    let current = edgeAdjacency.get(start);
    while (((current !== start) && edgeAdjacency.has(current))) {
      polygon.push(current);
      current = edgeAdjacency.get(current);
    }
    if ((polygon.length >= 3)) {
      result.push(polygon);
    } else {
      result.push(Array.from<any>((faces.slice(`${triIndices[0]}`) as Iterable<number>)));
    }
  }
  return result;
}

export function _mergeCoplanarNgons(ngons: Map<number, Array<number>>, faces: IndicesArray, verts: CoordinatesArray, triEdges: any[], parent: Array<number>, find: any, union: any, angleTolerance: number): void {
  let e: any, na: any, nb: any, newNgons: any, ngonEdgeToNgons: any, ngonNormals: any, ra: any, rb: any, root: any, rootA: any, rootB: any, v0: any, v1: any, v2: any;
  ngonNormals = new Map<any, any>();
  ngonEdgeToNgons = new Map<any, any>();
  const ngonRoots = Array.from<any>([...ngons.keys()]);
  for (root of ngonRoots) {
    const triIndices = ngons.get(root);
    const f0 = faces.slice(`${triIndices[0]}`);
    [v0, v1, v2] = [verts.slice(`${(f0.get([0]) as number)}`), verts.slice(`${(f0.get([1]) as number)}`), verts.slice(`${(f0.get([2]) as number)}`)];
    const edge1 = np.subtract(v1, v0);
    const edge2 = np.subtract(v2, v0);
    let normal = np.cross(edge1, edge2);
    const norm = (np.linalg.norm(normal) as number);
    if ((norm > 1e-08)) {
      normal = np.divide(normal, norm);
    }
    ngonNormals.set(root, normal);
    const ngonEdges = new Set<any>();
    for (const triIdx of triIndices) {
      for (e of triEdges[triIdx]) {
        ngonEdges.add(e);
      }
    }
    for (e of ngonEdges) {
      (ngonEdgeToNgons.has(e) ? ngonEdgeToNgons : ngonEdgeToNgons.set(e, [])).get(e).push(root);
    }
  }
  for (const [edge, rootList] of [...ngonEdgeToNgons.entries()]) {
    if ((rootList.length !== 2)) {
      continue;
    }
    [rootA, rootB] = [rootList[0], rootList[1]];
    if ((rootA === rootB)) {
      continue;
    }
    [ra, rb] = [find(rootA), find(rootB)];
    if ((ra === rb)) {
      continue;
    }
    [na, nb] = [ngonNormals.get(rootA), ngonNormals.get(rootB)];
    const dot = Math.max(Math.min(Number(np.dot(na, nb)), 1.0), (-1.0));
    const angle = Math.acos(dot);
    if ((angle < angleTolerance)) {
      union(rootA, rootB);
    }
  }
  newNgons = new Map<any, any>();
  for (root of ngonRoots) {
    const newRoot = find(root);
    (newNgons.has(newRoot) ? newNgons : newNgons.set(newRoot, [])).get(newRoot).push(...(ngons.get(root) as any));
  }
  ngons.clear();
  newNgons.forEach((v: any, k: any) => ngons.set(k, v));
}
