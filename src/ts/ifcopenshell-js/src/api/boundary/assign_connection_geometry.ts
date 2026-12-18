// Transpiled from src/ifcopenshell-python/ifcopenshell/api/boundary/assign_connection_geometry.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export function assignConnectionGeometry(file: ifcopenshell.File, relSpaceBoundary: ifcopenshell.EntityInstance, outerBoundary: Array<any> | np.NDArray, location: [number, number, number], axis: [number, number, number], refDirection: [number, number, number], options: { innerBoundaries?: Array<any> | np.NDArray | null; unitScale?: number | null; } = {}): void {
  let { innerBoundaries = null, unitScale = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  usecase.rel_space_boundary = relSpaceBoundary;
  usecase.outer_boundary = util_shape_builder.V(outerBoundary);
  usecase.inner_boundaries = util_shape_builder.V((innerBoundaries ?? []));
  usecase.location = util_shape_builder.V(location);
  usecase.axis = util_shape_builder.V(axis);
  usecase.ref_direction = util_shape_builder.V(refDirection);
  usecase.unit_scale = ((unitScale != null) ? unitScale : util_unit.calculateUnitScale(file));
  { usecase.execute(); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  rel_space_boundary!: ifcopenshell.EntityInstance;
  outer_boundary!: np.NDArray;
  inner_boundaries!: np.NDArray;
  location!: np.NDArray;
  axis!: np.NDArray;
  ref_direction!: np.NDArray;
  unit_scale!: number;
  execute(): any {
    const outerBoundary = this.createPolyline(this.outer_boundary);
    const innerBoundaries = (Array.from<any>(Array.from<any>((this.inner_boundaries as Iterable<np.NDArray>)).map((boundary: any) => (this.createPolyline(boundary)))) as any);
    const plane = this.createPlane(this.location, this.axis, this.ref_direction);
    const curveBoundedPlane = this.file.create("IfcCurveBoundedPlane", [plane, outerBoundary, innerBoundaries]);
    const connectionGeometry = this.file.create("IfcConnectionSurfaceGeometry", [curveBoundedPlane]);
    this.rel_space_boundary.ConnectionGeometry = connectionGeometry;
    return null;
  }

  createPoint(point: np.NDArray): ifcopenshell.EntityInstance {
    return this.file.create("IfcCartesianPoint", [util_shape_builder.ifcSafeVectorType(np.divide(point, this.unit_scale))]);
  }

  closePolyline(points: any): Array<ifcopenshell.EntityInstance> {
    return [...points, ...[points[0]]];
  }

  createPolyline(points: any): ifcopenshell.EntityInstance {
    if (np.allclose(points.slice("0"), points.slice("-1"))) {
      points = points.slice(`0:${(points.shape[0] - 1)}`);
    }
    const ifcPoints = (Array.from<any>(Array.from<any>((points as Iterable<np.NDArray>)).map((point: any) => (this.createPoint(point)))) as any);
    return this.file.create("IfcPolyline", [this.closePolyline(ifcPoints)]);
  }

  createPlane(location: np.NDArray, axis: np.NDArray, refDirection: np.NDArray): ifcopenshell.EntityInstance {
    return this.file.create("IfcPlane", [this.file.create("IfcAxis2Placement3D", [this.createPoint(location), this.file.create("IfcDirection", [util_shape_builder.ifcSafeVectorType(axis)]), this.file.create("IfcDirection", [util_shape_builder.ifcSafeVectorType(refDirection)])])]);
  }

}
