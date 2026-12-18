// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/regenerate_wall_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_context_add_context from "../../api/context/add_context.js";
import * as api_geometry_add_boolean from "../../api/geometry/add_boolean.js";
import * as api_geometry_assign_representation from "../../api/geometry/assign_representation.js";
import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as np from "numpy-ts";
import * as util_element from "../../util/element.js";
import * as util_placement from "../../util/placement.js";
import * as util_representation from "../../util/representation.js";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export type PrioritisedLayer = { priority: number; thickness: number; }; export const PrioritisedLayer = (priority: number, thickness: number): PrioritisedLayer => ({ priority, thickness });

export type WallVectors = {
  z: np.NDArray;
  y: np.NDArray;
  a: number;
  d: number;
  h: number;
};

export function regenerateWallRepresentation(file: ifcopenshell.File, wall: ifcopenshell.EntityInstance, options: { length?: number; height?: number; angle?: number | null; } = {}): ifcopenshell.EntityInstance | null {
  let { length = 1.0, height = 1.0, angle = null, } = options;
  return new Regenerator(file).regenerate(wall, { length, height, angle });
}

export class Regenerator {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  constructor(file: ifcopenshell.File) {
    let plan: any;
    this.file = file;
    this.body = util_representation.getContext(file, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
    this.axis = util_representation.getContext(file, "Plan", { subcontext: "Axis", targetView: "GRAPH_VIEW" });
    this.unit_scale = util_unit.calculateUnitScale(file);
    this.is_angled = false;
    if (!(this.axis)) {
      if (!((plan = util_representation.getContext(file, "Plan")))) {
        plan = api_context_add_context.addContext(file, { contextType: "Plan" });
      }
      this.axis = api_context_add_context.addContext(file, { contextType: "Plan", contextIdentifier: "Axis", targetView: "GRAPH_VIEW", parent: plan });
    }
  }

  regenerate(wall: ifcopenshell.EntityInstance, options: { length?: number; height?: number; angle?: number | null; } = {}): ifcopenshell.EntityInstance | null {
    let { length = 1.0, height = 1.0, angle = null, } = options;
    let atpathVector: any, children: any, elements: any, endPoints: any, item: any, layers1: any, layers2: any, magnitude: any, matrix: any, maxx: any, maxy: any, maxyMaxx: any, maxyMinx: any, minx: any, miny: any, minyMaxx: any, minyMinx: any, newx: any, oldRep: any, operands: any, p1: any, p2: any, point: any, points: any, profile: any, profiles: any, rel: any, remainingPathPoints: any, splitPoints: any, splits: any, startPoints: any, wall2: any;
    this.fallback_length = (length / this.unit_scale);
    this.fallback_height = (height / this.unit_scale);
    this.fallback_angle = angle;
    const layers = this.getLayers(wall);
    if (!(layers.length > 0)) {
      return null;
    }
    const reference = util_representation.getReferenceLine(wall, { fallbackLength: this.fallback_length });
    this.reference_p1 = reference[0];
    this.reference_p2 = reference[1];
    this.wall_vectors = this.getWallVectors(wall);
    const axes = this.getAxes(wall, reference, layers, this.wall_vectors["a"]);
    this.miny = (axes[0][0].get([1]) as number);
    this.maxy = (axes.at(-1)[0].get([1]) as number);
    this.end_point = null;
    this.start_points = [];
    this.start_vector = np.asarray([0.0, 0.0, 1.0]);
    this.start_offset = 0.0;
    this.atpath_points = [];
    this.split_points = [];
    this.maxpath_points = [];
    this.minpath_points = [];
    this.end_points = [];
    this.end_vector = np.asarray([0.0, 0.0, 1.0]);
    this.end_offset = 0.0;
    const manualBooleans = this.getManualBooleans(wall);
    for (rel of wall.ConnectedTo) {
      if (rel.isA("IfcRelConnectsPathElements")) {
        wall2 = rel.RelatedElement;
        layers1 = this.combineLayers([...layers], rel.RelatingPriorities);
        layers2 = this.combineLayers(this.getLayers(wall2), rel.RelatedPriorities);
        if ((!(layers1.length > 0) || !(layers2.length > 0))) {
          continue;
        }
        this.join(wall, wall2, layers1, layers2, rel.RelatingConnectionType, rel.RelatedConnectionType);
      }
    }
    for (rel of wall.ConnectedFrom) {
      if (rel.isA("IfcRelConnectsPathElements")) {
        wall2 = rel.RelatingElement;
        layers1 = this.combineLayers([...layers], rel.RelatedPriorities);
        layers2 = this.combineLayers(this.getLayers(wall2), rel.RelatingPriorities);
        if ((!(layers1.length > 0) || !(layers2.length > 0))) {
          continue;
        }
        this.join(wall, wall2, layers1, layers2, rel.RelatedConnectionType, rel.RelatingConnectionType);
      }
    }
    miny = (axes.at(-2)[0].get([1]) as number);
    maxy = (axes.at(-1)[0].get([1]) as number);
    if (!(this.start_points.length > 0)) {
      minx = (axes[0][0].get([0]) as number);
      this.start_points = [np.asarray([minx, (axes[0][0].get([1]) as number)]), np.asarray([minx, (axes.at(-1)[0].get([1]) as number)])];
    }
    if (!(this.end_points.length > 0)) {
      maxx = (axes[0][1].get([0]) as number);
      this.end_points = [np.asarray([maxx, (axes[0][0].get([1]) as number)]), np.asarray([maxx, (axes.at(-1)[0].get([1]) as number)])];
    }
    if (((this.start_points[0].get([1]) as number) > (this.start_points.at(-1).get([1]) as number))) {
      this.start_points.reverse();
    }
    if (((this.end_points[0].get([1]) as number) > (this.end_points.at(-1).get([1]) as number))) {
      this.end_points.reverse();
    }
    const builder = new util_shape_builder.ShapeBuilder(this.file);
    const offset = (manualBooleans.length > 0 ? null : np.multiply(this.reference_p1, (-1)));
    if (this.is_angled) {
      startPoints = this.start_points.map((p: any) => (p.copy()));
      endPoints = this.end_points.map((p: any) => (p.copy()));
      if ((this.end_offset > 0)) {
        for (point of endPoints) {
          point.set([0], (point.get([0]) as number) + this.end_offset);
        }
      }
      if ((this.start_offset < 0)) {
        for (point of startPoints) {
          point.set([0], (point.get([0]) as number) + this.start_offset);
        }
      }
      points = [];
      points.push(...(startPoints as any));
      endPoints.reverse();
      points.push(...(endPoints as any));
      item = builder.extrude(builder.polyline(points, { closed: true, positionOffset: offset }), { magnitude: this.wall_vectors["d"], extrusionVector: this.wall_vectors["z"] });
      operands = [];
      if (!(np.allclose(this.start_vector, np.asarray([0.0, 0.0, 1.0])))) {
        points = [...this.start_points];
        while (util_shape_builder.isX((points[0].get([1]) as number), (points[1].get([1]) as number))) {
          points.shift();
        }
        while (util_shape_builder.isX((points.at(-1).get([1]) as number), (points.at(-2).get([1]) as number))) {
          points.pop();
        }
        newx = ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a - b : np.subtract(np.asarray(a), b))(Math.min(...points.map((p: any) => ((p.get([0]) as number)))), Math.abs(this.start_offset));
        p1 = points.at(-1).copy();
        p1.set([0], newx);
        p2 = p1.copy();
        p2.set([1], (points[0].get([1]) as number));
        points.push(...([p1, p2] as any));
        magnitude = (np.linalg.norm(np.multiply(this.start_vector, (this.wall_vectors["h"] / (this.start_vector.get([2]) as number)))) as number);
        operands.push(builder.extrude(builder.polyline(points, { closed: true, positionOffset: offset }), { magnitude, extrusionVector: this.start_vector }));
      }
      if (!(np.allclose(this.end_vector, np.asarray([0.0, 0.0, 1.0])))) {
        points = [...this.end_points];
        while (util_shape_builder.isX((points[0].get([1]) as number), (points[1].get([1]) as number))) {
          points.shift();
        }
        while (util_shape_builder.isX((points.at(-1).get([1]) as number), (points.at(-2).get([1]) as number))) {
          points.pop();
        }
        newx = ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a + b : np.add(np.asarray(a), b))(Math.max(...points.map((p: any) => ((p.get([0]) as number)))), Math.abs(this.end_offset));
        p1 = points.at(-1).copy();
        p1.set([0], newx);
        p2 = p1.copy();
        p2.set([1], (points[0].get([1]) as number));
        points.push(...([p1, p2] as any));
        magnitude = (np.linalg.norm(np.multiply(this.end_vector, (this.wall_vectors["h"] / (this.end_vector.get([2]) as number)))) as number);
        operands.push(builder.extrude(builder.polyline(points, { closed: true, positionOffset: offset }), { magnitude, extrusionVector: this.end_vector }));
      }
      for ([atpathVector, points] of this.atpath_points) {
        if ((points.length <= 2)) {
          continue;
        }
        magnitude = (np.linalg.norm(np.multiply(atpathVector, (this.wall_vectors["h"] / (atpathVector.get([2]) as number)))) as number);
        operands.push(builder.extrude(builder.polyline(points, { closed: true, positionOffset: offset }), { magnitude, extrusionVector: atpathVector }));
      }
      if (operands.length > 0) {
        item = api_geometry_add_boolean.addBoolean(this.file, item, operands).at(-1);
      }
    } else {
      profiles = [];
      minx = Math.max(...this.start_points.map((p: any) => ((p.get([0]) as number))));
      maxx = Math.min(...this.end_points.map((p: any) => ((p.get([0]) as number))));
      splitPoints = [];
      for (points of [...this.split_points].sort((a: any, b: any) => (((x: any) => (x[0].get([0]) as number)))(a) - (((x: any) => (x[0].get([0]) as number)))(b))) {
        if (points.map((p: any) => ((((p.get([0]) as number) > maxx) || ((p.get([0]) as number) < minx)))).some(Boolean)) {
          continue;
        }
        splitPoints.push(points);
      }
      startPoints = this.start_points.map((p: any) => (p.copy()));
      endPoints = this.end_points.map((p: any) => (p.copy()));
      splitPoints.splice(0, 0, startPoints);
      splitPoints.push(endPoints);
      splits = splitPoints[Symbol.iterator]();
      if ((maxy < miny)) {
        [this.maxpath_points, this.minpath_points] = [this.minpath_points, this.maxpath_points];
        if (this.maxpath_points.length > 0) {
          this.maxpath_points[0] = Array.from<any>(Array.from<any>(this.maxpath_points[0]).reverse());
        }
        if (this.minpath_points.length > 0) {
          this.minpath_points[0] = Array.from<any>(Array.from<any>(this.minpath_points[0]).reverse());
        }
      }
      while (true) {
        const startSplit = ((r: IteratorResult<any>) => (r.done ? null : r.value))(splits.next());
        if (!(startSplit?.length > 0)) {
          break;
        }
        const endSplit = ((r: IteratorResult<any>) => (r.done ? null : r.value))(splits.next());
        if (!(endSplit?.length > 0)) {
          break;
        }
        maxyMinx = (startSplit.at(-1).get([0]) as number);
        maxyMaxx = (endSplit.at(-1).get([0]) as number);
        minyMinx = (startSplit[0].get([0]) as number);
        minyMaxx = (endSplit[0].get([0]) as number);
        points = startSplit;
        remainingPathPoints = [];
        for (const maxpathPoints of this.maxpath_points) {
          if ((((maxpathPoints[0].get([0]) as number) > maxyMinx) && ((maxpathPoints.at(-1).get([0]) as number) < maxyMaxx))) {
            points.push(...(maxpathPoints as any));
          } else {
            remainingPathPoints.push(maxpathPoints);
          }
        }
        this.maxpath_points = remainingPathPoints;
        points.push(...(((items: any, step: number): any => { const list = Array.from<any>(items); const ordered = step > 0 ? list : list.reverse(); const kept = ordered.filter((_: any, i: number) => i % Math.abs(step) === 0); return typeof items === "string" ? kept.join("") : kept; })(endSplit, (-1)) as any));
        remainingPathPoints = [];
        for (const minpathPoints of this.minpath_points) {
          if ((((minpathPoints[0].get([0]) as number) < minyMaxx) && ((minpathPoints.at(-1).get([0]) as number) > minyMinx))) {
            points.push(...(minpathPoints as any));
          } else {
            remainingPathPoints.push(minpathPoints);
          }
        }
        this.minpath_points = remainingPathPoints;
        profiles.push(builder.profile(builder.polyline(points, { closed: true, positionOffset: offset })));
      }
      for (points of [...this.maxpath_points, ...this.minpath_points]) {
        profiles.push(builder.profile(builder.polyline(points, { closed: true, positionOffset: offset })));
      }
      if ((profiles.length > 1)) {
        profile = this.file.create("IfcCompositeProfileDef", { ...["AREA"], Profiles: profiles });
      } else {
        profile = profiles[0];
      }
      item = builder.extrude(profile, { magnitude: this.wall_vectors["d"], extrusionVector: this.wall_vectors["z"] });
    }
    for (const boolean of this.getManualBooleans(wall)) {
      boolean.FirstOperand = item;
      item = boolean;
    }
    const bodyRep = builder.getRepresentation(this.body, [item]);
    if ((oldRep = util_representation.getRepresentation(wall, this.body))) {
      util_element.replaceElement(oldRep, bodyRep);
      util_element.removeDeep2(this.file, oldRep);
    } else {
      api_geometry_assign_representation.assignRepresentation(this.file, wall, bodyRep);
    }
    item = builder.polyline([this.reference_p1, this.reference_p2], { positionOffset: offset });
    const axisRep = builder.getRepresentation(this.axis, [item]);
    if ((oldRep = util_representation.getRepresentation(wall, this.axis))) {
      util_element.replaceElement(oldRep, axisRep);
      util_element.removeDeep2(this.file, oldRep);
    } else {
      api_geometry_assign_representation.assignRepresentation(this.file, wall, axisRep);
    }
    if ((!(np.allclose(this.reference_p1, np.asarray([0.0, 0.0]))) && !(manualBooleans.length > 0))) {
      children = [];
      for (const referencedPlacement of wall.ObjectPlacement.ReferencedByPlacements) {
        matrix = util_placement.getPlacement({ placement: referencedPlacement });
        children.push([matrix, referencedPlacement.PlacesObject]);
      }
      matrix = util_placement.getPlacement({ placement: wall.ObjectPlacement });
      np.copyto(matrix.slice(":", "3"), np.matmul(matrix, np.concatenate([this.reference_p1, np.asarray([0, 1])])));
      api_geometry_edit_object_placement.editObjectPlacement(this.file, wall, { matrix, isSi: false, shouldTransformChildren: true });
      for ([matrix, elements] of children) {
        for (const element of elements) {
          api_geometry_edit_object_placement.editObjectPlacement(this.file, element, { matrix, isSi: false, shouldTransformChildren: true });
        }
      }
    }
    return bodyRep;
  }

  join(wall1: ifcopenshell.EntityInstance, wall2: ifcopenshell.EntityInstance, layers1: any, layers2: any, connection1: string, connection2: string): void {
    let axes2Iter: any, firstY: any, lastAxis2: any, lastY: any, layer1: any, layer2: any, layers1Iter: any, layers2Iter: any, nextLayer1: any, nextLayer2: any, p1: any, p2: any, points: any, segment: any, x: any, y: any, ys: any;
    if (((connection1 === "NOTDEFINED") || (connection2 === "NOTDEFINED"))) {
      return null;
    }
    if (((connection1 === "ATPATH") && (connection2 === "ATPATH"))) {
      return null;
    }
    const reference1 = util_representation.getReferenceLine(wall1, { fallbackLength: this.fallback_length });
    const reference2 = util_representation.getReferenceLine(wall2, { fallbackLength: this.fallback_length });
    const wallVectors2 = this.getWallVectors(wall2);
    let axes1 = this.getAxes(wall1, reference1, layers1, this.wall_vectors["a"]);
    let axes2 = this.getAxes(wall2, reference2, layers2, wallVectors2["a"]);
    const matrix1i = np.linalg.inv(np.ascontiguousarray(util_placement.getPlacement({ placement: wall1.ObjectPlacement })));
    const matrix2 = util_placement.getPlacement({ placement: wall2.ObjectPlacement });
    for (const axis of axes2) {
      axis[0] = np.matmul(np.matmul(matrix1i, matrix2), np.concatenate([axis[0], np.asarray([0, 1])])).slice(":2");
      axis[1] = np.matmul(np.matmul(matrix1i, matrix2), np.concatenate([axis[1], np.asarray([0, 1])])).slice(":2");
    }
    reference2[0] = np.matmul(np.matmul(matrix1i, matrix2), np.concatenate([reference2[0], np.asarray([0, 1])])).slice(":2");
    reference2[1] = np.matmul(np.matmul(matrix1i, matrix2), np.concatenate([reference2[1], np.asarray([0, 1])])).slice(":2");
    wallVectors2["z"] = np.matmul(np.matmul(matrix1i, matrix2), np.append(wallVectors2["z"], 0.0)).slice(":3");
    wallVectors2["y"] = np.matmul(np.matmul(matrix1i, matrix2), np.append(wallVectors2["y"], 0.0)).slice(":3");
    let axis2 = axes2[0];
    if (util_shape_builder.isX((axis2[0].get([1]) as number), (axis2[1].get([1]) as number))) {
      return null;
    }
    if ((connection1 === "ATEND")) {
      if (((axes2[0][0].get([0]) as number) > (axes2.at(-1)[0].get([0]) as number))) {
        axes2 = Array.from<any>(Array.from<any>(axes2).reverse());
        layers2 = Array.from<any>(Array.from<any>(layers2).reverse());
      }
    } else if ((connection1 === "ATSTART")) {
      if (((axes2.at(-1)[0].get([0]) as number) > (axes2[0][0].get([0]) as number))) {
        axes2 = Array.from<any>(Array.from<any>(axes2).reverse());
        layers2 = Array.from<any>(Array.from<any>(layers2).reverse());
      }
    }
    axis2 = axes2[0];
    if ((connection2 === "ATSTART")) {
      axis2 = [axis2[1], axis2[0]];
    }
    if (((axis2[0].get([1]) as number) < (axis2[1].get([1]) as number))) {
      if (((axes1.at(-1)[0].get([1]) as number) < (axes1[0][0].get([1]) as number))) {
        axes1 = Array.from<any>(Array.from<any>(axes1).reverse());
        layers1 = Array.from<any>(Array.from<any>(layers1).reverse());
      }
    } else if (((axes1[0][0].get([1]) as number) < (axes1.at(-1)[0].get([1]) as number))) {
      axes1 = Array.from<any>(Array.from<any>(axes1).reverse());
      layers1 = Array.from<any>(Array.from<any>(layers1).reverse());
    }
    if ((connection1 === "ATPATH")) {
      const firstAxis2 = axes2[0];
      lastAxis2 = axes2.at(-1);
      firstY = (axes1[0][0].get([1]) as number);
      lastY = (axes1.at(-1)[0].get([1]) as number);
      const p0 = np.asarray([util_shape_builder.intersectXAxis2d(...(firstAxis2 as [any, any]), { y: firstY }), firstY]);
      const pN = np.asarray([util_shape_builder.intersectXAxis2d(...(lastAxis2 as [any, any]), { y: firstY }), firstY]);
      points = [p0];
      axes2Iter = axes2[Symbol.iterator]();
      axis2 = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next());
      for (layer2 of layers2) {
        ys = axes1.map((a: any) => ((a[0].get([1]) as number)))[Symbol.iterator]();
        y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
        for (layer1 of layers1) {
          if ((layer2.priority <= layer1.priority)) {
            break;
          }
          y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
        }
        p1 = np.asarray([util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y }), y]);
        axis2 = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next());
        p2 = np.asarray([util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y }), y]);
        if ((points.length > 0 && np.allclose(points.at(-1), p1))) {
          points[points.length - 1] = p2;
        } else {
          points.push(...([p1, p2] as any));
        }
      }
      if (!(np.allclose(points.at(-1), pN))) {
        points.push(pN);
      }
      const splitYs = new Set<any>([firstY, lastY]);
      segment = [];
      const atpathVector = this.getJoinVector(this.wall_vectors["y"], wallVectors2["y"]);
      this.atpath_points.push([atpathVector, points]);
      for (const point of points) {
        segment.push(point);
        if ((segment.length === 1)) {
          continue;
        } else if (((a: Set<any>, b: Set<any>) => a.size === b.size && [...a].every(v => b.has(v)))(new Set<any>([(segment[0].get([1]) as number), (segment.at(-1).get([1]) as number)]), splitYs)) {
          if (((segment[0].get([1]) as number) > (segment.at(-1).get([1]) as number))) {
            segment.reverse();
          }
          this.split_points.push(segment);
          segment = [];
        } else if (((segment[0].get([1]) as number) === (segment.at(-1).get([1]) as number))) {
          if (((segment[0].get([1]) as number) === this.maxy)) {
            if (((segment[0].get([0]) as number) > (segment.at(-1).get([0]) as number))) {
              segment.reverse();
            }
            this.maxpath_points.push(segment);
          } else if (((segment[0].get([1]) as number) === this.miny)) {
            if (((segment.at(-1).get([0]) as number) > (segment[0].get([0]) as number))) {
              segment.reverse();
            }
            this.minpath_points.push(segment);
          }
          segment = [];
        }
      }
    } else if ((connection2 === "ATPATH")) {
      points = [];
      ys = axes1.map((a: any) => ((a[0].get([1]) as number)))[Symbol.iterator]();
      y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
      for (layer1 of layers1) {
        axes2Iter = axes2[Symbol.iterator]();
        axis2 = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next());
        for (layer2 of layers2) {
          if ((layer1.priority <= layer2.priority)) {
            break;
          }
          axis2 = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next());
        }
        x = util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y });
        p1 = np.asarray([x, y]);
        y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
        x = util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y });
        p2 = np.asarray([x, y]);
        if ((points.length > 0 && np.allclose(points.at(-1), p1))) {
          points.push(p2);
        } else {
          points.push(...([p1, p2] as any));
        }
      }
      if ((connection1 === "ATSTART")) {
        this.start_points = points;
        this.start_vector = this.getJoinVector(this.wall_vectors["y"], wallVectors2["y"]);
        this.start_offset = (np.multiply(this.start_vector, (this.wall_vectors["h"] / (this.start_vector.get([2]) as number))).get([0]) as number);
        this.reference_p1.set([0], util_shape_builder.intersectXAxis2d(...(reference2 as [any, any]), { y: (reference1[0].get([1]) as number) }));
      } else if ((connection1 === "ATEND")) {
        this.end_points = points;
        this.end_vector = this.getJoinVector(this.wall_vectors["y"], wallVectors2["y"]);
        this.end_offset = (np.multiply(this.end_vector, (this.wall_vectors["h"] / (this.end_vector.get([2]) as number))).get([0]) as number);
        this.reference_p2.set([0], util_shape_builder.intersectXAxis2d(...(reference2 as [any, any]), { y: (reference1[0].get([1]) as number) }));
      }
    } else {
      lastY = (axes1.at(-1)[0].get([1]) as number);
      ys = axes1.map((a: any) => ((a[0].get([1]) as number)))[Symbol.iterator]();
      lastAxis2 = axes2.at(-1);
      axes2Iter = axes2[Symbol.iterator]();
      axis2 = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next());
      y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
      x = util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y });
      points = [np.asarray([x, y])];
      layers1Iter = layers1[Symbol.iterator]();
      layers2Iter = layers2[Symbol.iterator]();
      nextLayer1 = ((r: IteratorResult<any>) => (r.done ? null : r.value))(layers1Iter.next());
      nextLayer2 = ((r: IteratorResult<any>) => (r.done ? null : r.value))(layers2Iter.next());
      while (true) {
        if (((nextLayer1 == null) || (nextLayer2 == null))) {
          break;
        }
        if ((nextLayer1.priority > nextLayer2.priority)) {
          axis2 = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next());
          x = util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y });
          nextLayer2 = ((r: IteratorResult<any>) => (r.done ? null : r.value))(layers2Iter.next());
        } else if ((nextLayer2.priority > nextLayer1.priority)) {
          y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
          x = util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y });
          nextLayer1 = ((r: IteratorResult<any>) => (r.done ? null : r.value))(layers1Iter.next());
        } else {
          y = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(ys.next());
          x = util_shape_builder.intersectXAxis2d(...(((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(axes2Iter.next()) as [any, any]), { y });
          nextLayer1 = ((r: IteratorResult<any>) => (r.done ? null : r.value))(layers1Iter.next());
          nextLayer2 = ((r: IteratorResult<any>) => (r.done ? null : r.value))(layers2Iter.next());
        }
        points.push(np.asarray([x, y]));
      }
      if (((points.at(-1).get([1]) as number) !== lastY)) {
        points.push(np.asarray([util_shape_builder.intersectXAxis2d(...(lastAxis2 as [any, any]), { y: lastY }), lastY]));
      }
      if ((connection1 === "ATSTART")) {
        this.start_points = points;
        this.start_vector = this.getJoinVector(this.wall_vectors["y"], wallVectors2["y"]);
        this.start_offset = (np.multiply(this.start_vector, (this.wall_vectors["h"] / (this.start_vector.get([2]) as number))).get([0]) as number);
        this.reference_p1.set([0], util_shape_builder.intersectXAxis2d(...(reference2 as [any, any]), { y: (reference1[0].get([1]) as number) }));
      } else if ((connection1 === "ATEND")) {
        this.end_points = points;
        this.end_vector = this.getJoinVector(this.wall_vectors["y"], wallVectors2["y"]);
        this.end_offset = (np.multiply(this.end_vector, (this.wall_vectors["h"] / (this.end_vector.get([2]) as number))).get([0]) as number);
        this.reference_p2.set([0], util_shape_builder.intersectXAxis2d(...(reference2 as [any, any]), { y: (reference1[0].get([1]) as number) }));
      }
    }
  }

  getLayers(wall: ifcopenshell.EntityInstance): Array<PrioritisedLayer> {
    const material = util_element.getMaterial(wall, { shouldSkipUsage: true });
    if ((!(material) || !(material.isA("IfcMaterialLayerSet")))) {
      return [];
    }
    return material.MaterialLayers.map((l: any) => (PrioritisedLayer((("Priority" in Object(l) ? l["Priority"] : 0) || 0), l.LayerThickness)));
  }

  combineLayers(layers: Array<PrioritisedLayer>, overridePriorities: Array<number> | null): Array<PrioritisedLayer> {
    let results: any;
    results = [];
    if (overridePriorities?.length > 0) {
      for (const [i, priority] of Array.from<any>(overridePriorities.slice(0, layers.length)).entries()) {
        layers[i] = PrioritisedLayer(priority, layers[i].thickness);
      }
    }
    if (!(layers.length > 0)) {
      return [];
    }
    results = [layers.shift()];
    for (const layer of layers) {
      if (!(layer.thickness)) {
        continue;
      }
      if ((layer.priority === results.at(-1).priority)) {
        results[results.length - 1] = PrioritisedLayer(layer.priority, (results.at(-1).thickness + layer.thickness));
      } else {
        results.push(layer);
      }
    }
    return results;
  }

  getWallVectors(wall: ifcopenshell.EntityInstance): WallVectors {
    let a: any, body: any, d: any, h: any, y: any, z: any;
    if ((body = util_representation.getRepresentation(wall, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" }))) {
      for (let item of util_representation.resolveRepresentation(body).Items) {
        while (item.isA("IfcBooleanResult")) {
          item = item.FirstOperand;
        }
        if (item.isA("IfcExtrudedAreaSolid")) {
          z = np.asarray(item.ExtrudedDirection.DirectionRatios);
          z = np.divide(z, (np.linalg.norm(z) as number));
          y = np.cross(z, np.asarray([1.0, 0.0, 0.0]));
          d = item.Depth;
          h = (np.multiply(z, d).get([2]) as number);
          a = util_shape_builder.npAngleSigned(np.asarray([0.0, 1.0]), z.slice("1:"));
          if (!(util_shape_builder.isX(a, 0))) {
            this.is_angled = true;
          }
          return ({ "z": z, "y": y, "a": a, "d": d, "h": h });
        }
      }
    } else if (this.fallback_angle) {
      a = this.fallback_angle;
      z = np.asarray([0.0, Math.sin(a), Math.cos(a)]);
      y = np.cross(z, np.asarray([1.0, 0.0, 0.0]));
      h = this.fallback_height;
      d = (np.linalg.norm(np.multiply(z, (h / (z.get([2]) as number)))) as number);
      if (!(util_shape_builder.isX(a, 0))) {
        this.is_angled = true;
      }
      return ({ "z": z, "y": y, "a": a, "d": d, "h": h });
    }
    return ({ "z": np.asarray([0.0, 0.0, 1.0]), "y": np.asarray([0.0, 1.0, 0.0]), "a": 0.0, "d": this.fallback_height, "h": this.fallback_height });
  }

  getJoinVector(y1: np.NDArray, y2: np.NDArray): np.NDArray {
    const result = np.cross(y1, y2);
    if (((result.get([2]) as number) < 0)) {
      return np.multiply(result, (-1));
    }
    return result;
  }

  getAxes(wall: ifcopenshell.EntityInstance, reference: Array<np.NDArray>, layers: Array<PrioritisedLayer>, angle: number): Array<Array<np.NDArray>> {
    let axes: any, usage: any;
    axes = [reference.map((p: any) => (p.copy()))];
    let senseFactor = 1;
    if (((usage = util_element.getMaterial(wall)) && usage.isA("IfcMaterialLayerSetUsage"))) {
      for (const point of axes[0]) {
        point.set([1], (point.get([1]) as number) + usage.OffsetFromReferenceLine);
      }
      senseFactor = ((usage.DirectionSense === "POSITIVE") ? 1 : (-1));
    }
    for (const layer of layers) {
      const yOffset = ((layer.thickness * senseFactor) / Math.cos(angle));
      axes.push(axes.at(-1).map((p: any) => (np.add(p.copy(), np.asarray([0.0, yOffset])))));
    }
    return axes;
  }

  getManualBooleans(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
    let pset: any;
    if (Object.keys((pset = util_element.getPset(element, "BBIM_Boolean")) ?? {}).length > 0) {
      try {
        return Array.from<any>(JSON.parse(pset["Data"])).map((booleanId: any) => (this.file.byId(booleanId)));
      } catch (error) {
        return [];
      }
    }
    return [];
  }

}
