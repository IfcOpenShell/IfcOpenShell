// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/create_2pt_wall.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_add_wall_representation from "../../api/geometry/add_wall_representation.js";
import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as np from "numpy-ts";
import * as util_unit from "../../util/unit.js";

export function create2ptWall(file: ifcopenshell.File, element: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance, p1: [number, number], p2: [number, number], elevation: any, height: any, thickness: any, options: { isSi?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { isSi = true, } = options;
  const siConversion = util_unit.calculateUnitScale(file);
  let p1_ = np.asarray(p1).astype("float64");
  const p2_ = np.asarray(p2).astype("float64");
  let length = Number((np.linalg.norm(np.subtract(p2_, p1_)) as number));
  if (!(isSi)) {
    length = convertUnitToSi(length, siConversion);
    height = convertUnitToSi(height, siConversion);
    thickness = convertUnitToSi(thickness, siConversion);
    p1_ = convertUnitToSi(p1_, siConversion);
    elevation = convertUnitToSi(elevation, siConversion);
  }
  const representation = api_geometry_add_wall_representation.addWallRepresentation(file, context, { length, height, thickness });
  let v = np.subtract(p2_, p1_);
  v = np.divide(v, Number((np.linalg.norm(v) as number)));
  const matrix = np.asarray([[(v.get([0]) as number), (-(v.get([1]) as number)), 0, (p1_.get([0]) as number)], [(v.get([1]) as number), (v.get([0]) as number), 0, (p1_.get([1]) as number)], [0, 0, 1, elevation], [0, 0, 0, 1]]);
  api_geometry_edit_object_placement.editObjectPlacement(file, element, { matrix });
  return representation;
}

export function convertUnitToSi(co: number | np.NDArray, siConversion: number): any {
  return ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a * b : np.multiply(np.asarray(a), b))(co, siConversion);
}
