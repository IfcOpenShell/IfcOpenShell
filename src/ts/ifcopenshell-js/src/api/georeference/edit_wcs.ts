// Transpiled from src/ifcopenshell-python/ifcopenshell/api/georeference/edit_wcs.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export function editWcs(file: ifcopenshell.File, options: { x?: number; y?: number; z?: number; rotation?: number; isSi?: boolean; } = {}): void {
  let { x = 0.0, y = 0.0, z = 0.0, rotation = 0.0, isSi = true, } = options;
  let placement: any, point: any, xaxisX: any, xaxisY: any, xyz: any;
  const unitScale = util_unit.calculateUnitScale(file);
  const builder = new util_shape_builder.ShapeBuilder(file);
  if ((Math.abs((rotation) - (0)) <= 1e-08 + 1e-05 * Math.abs(0))) {
    xaxisX = 1.0;
    xaxisY = 0.0;
  } else {
    xaxisX = Math.cos(((v: number) => v * Math.PI / 180)(rotation));
    xaxisY = Math.sin(((v: number) => v * Math.PI / 180)(rotation));
  }
  if ((Math.abs((x) - (0)) <= 1e-08 + 1e-05 * Math.abs(0) && Math.abs((y) - (0)) <= 1e-08 + 1e-05 * Math.abs(0) && Math.abs((z) - (0)) <= 1e-08 + 1e-05 * Math.abs(0))) {
    x = y = z = 0.0;
  }
  for (const context of file.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
    const oldWcs = context.WorldCoordinateSystem;
    if ((context.CoordinateSpaceDimension === 3)) {
      if (isSi) {
        xyz = [(x / unitScale), (y / unitScale), (z / unitScale)];
      } else {
        xyz = [x, y, z];
      }
      placement = builder.createAxis2Placement3d({ position: xyz, zAxis: [0.0, 0.0, 1.0], xAxis: [xaxisX, xaxisY, 0.0] });
    } else if ((context.CoordinateSpaceDimension === 2)) {
      if (isSi) {
        point = file.create("IfcCartesianPoint", [[(x / unitScale), (y / unitScale)]]);
      } else {
        point = file.create("IfcCartesianPoint", [[x, y]]);
      }
      placement = file.create("IfcAxis2Placement2D", [point, file.create("IfcDirection", [[xaxisX, xaxisY]])]);
    } else {
      if (!(false)) throw new Error(String(context));
    }
    context.WorldCoordinateSystem = placement;
    if ((file.getTotalInverses(oldWcs) === 0)) {
      util_element.removeDeep2(file, oldWcs);
    }
  }
}
