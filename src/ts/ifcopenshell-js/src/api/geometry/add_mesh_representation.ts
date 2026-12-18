// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_mesh_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as ndarray from "../../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export type T = any;

export type COORD_3D = [number, number, number];

export function addMeshRepresentation(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, vertices: Array<Array<Array<number> | any | np.NDArray> | np.NDArray>, options: { edges?: Array<Array<[number, number]>> | null; faces?: Array<Array<Array<number>>>; coordinateOffset?: Array<number> | any | np.NDArray | null; unitScale?: number | null; forceFacetedBrep?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { edges = null, faces = null, coordinateOffset = null, unitScale = null, forceFacetedBrep = false, } = options;
  if (!((faces != null))) throw new Error(`Currently 'faces' argument is not optional.`);
  if (!((faces.length !== 0))) throw new Error("AssertionError: len(faces) != 0");
  if (!((vertices.length !== 0))) throw new Error("AssertionError: len(vertices) != 0");
  if (!((faces.length === vertices.length))) throw new Error("AssertionError: len(faces) == len(vertices)");
  const usecase = new Usecase();
  usecase.file = file;
  if ((unitScale == null)) {
    unitScale = util_unit.calculateUnitScale(file);
  }
  let npVertices = np.multiply(ndarray.array(vertices, "float64"), (1 / unitScale));
  if ((coordinateOffset != null)) {
    npVertices = np.add(npVertices, np.asarray(coordinateOffset));
  }
  return usecase.execute(context, npVertices, faces, forceFacetedBrep);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  vertices!: np.NDArray;
  
  execute(context: ifcopenshell.EntityInstance, vertices: np.NDArray, faces: Array<Array<Array<number>>>, forceFacetedBrep: boolean): ifcopenshell.EntityInstance {
    this.builder = new util_shape_builder.ShapeBuilder(this.file);
    this.vertices = vertices;
    this.faces = faces;
    this.context = context;
    this.force_faceted_brep = forceFacetedBrep;
    return this.createMeshRepresentation();
  }

  createMeshRepresentation(): ifcopenshell.EntityInstance {
    if ((this.force_faceted_brep || (this.file.schema() === "IFC2X3"))) {
      return this.createFacetedBrep();
    }
    return this.createPolygonalFaceSet();
  }

  createFacetedBrep(): ifcopenshell.EntityInstance {
    let items: any;
    items = [];
    for (const i of Array.from({length: this.vertices.shape[0] - 0}, (_, i) => 0 + i)) {
      items.push(this.builder.facetedBrep(this.vertices.slice(`${i}`), this.faces[i]));
    }
    return this.file.create("IfcShapeRepresentation", [this.context, this.context.ContextIdentifier, "Brep", items]);
  }

  createPolygonalFaceSet(): ifcopenshell.EntityInstance {
    let items: any;
    items = [];
    for (const i of Array.from({length: this.vertices.shape[0] - 0}, (_, i) => 0 + i)) {
      items.push(this.builder.polygonalFaceSet(this.vertices.slice(`${i}`), this.faces[i]));
    }
    return this.file.create("IfcShapeRepresentation", [this.context, this.context.ContextIdentifier, "Tessellation", items]);
  }

}
