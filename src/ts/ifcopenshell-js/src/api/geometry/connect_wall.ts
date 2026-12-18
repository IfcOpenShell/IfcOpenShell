// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/connect_wall.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_connect_path from "../../api/geometry/connect_path.js";
import * as np from "numpy-ts";
import * as util_placement from "../../util/placement.js";
import * as util_representation from "../../util/representation.js";
import * as util_shape_builder from "../../util/shape_builder.js";

export function connectWall(file: ifcopenshell.File, wall1: ifcopenshell.EntityInstance, wall2: ifcopenshell.EntityInstance, options: { isAtpath?: boolean; } = {}): ifcopenshell.EntityInstance | null {
  let { isAtpath = false, } = options;
  let wall2End: any, x: any;
  const matrix1i = np.linalg.inv(np.ascontiguousarray(util_placement.getPlacement({ placement: wall1.ObjectPlacement })));
  const matrix2 = util_placement.getPlacement({ placement: wall2.ObjectPlacement });
  const axis1 = util_representation.getReferenceLine(wall1);
  const axis2 = util_representation.getReferenceLine(wall2);
  axis2[0] = np.matmul(np.matmul(matrix1i, matrix2), np.concatenate([axis2[0], np.asarray([0, 1])])).slice(":2");
  axis2[1] = np.matmul(np.matmul(matrix1i, matrix2), np.concatenate([axis2[1], np.asarray([0, 1])])).slice(":2");
  const midx = (((axis1[0].get([0]) as number) + (axis1[1].get([0]) as number)) / 2);
  const starty = (axis2[0].get([1]) as number);
  const endy = (axis2[1].get([1]) as number);
  const y = (axis1[0].get([1]) as number);
  if (((x = util_shape_builder.intersectXAxis2d(...(axis2 as [any, any]), { y })) == null)) {
    return null;
  }
  const wall1End = ((x > midx) ? "ATEND" : "ATSTART");
  if (isAtpath) {
    wall2End = "ATPATH";
  } else if ((Math.abs((y - starty)) < Math.abs((y - endy)))) {
    wall2End = "ATSTART";
  } else {
    wall2End = "ATEND";
  }
  return api_geometry_connect_path.connectPath(file, wall1, wall2, { relatingConnection: wall1End, relatedConnection: wall2End });
}
