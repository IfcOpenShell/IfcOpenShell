// Transpiled from src/ifcopenshell-python/ifcopenshell/api/grid/create_axis_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as np from "numpy-ts";
import { removeDeep2 } from "../../util/element.js";
import { getPlacement } from "../../util/placement.js";
import { V, ifcSafeVectorType, npApplyMatrix } from "../../util/shape_builder.js";
import { calculateUnitScale } from "../../util/unit.js";

export function createAxisCurve(file: ifcopenshell.File, options: { p1?: any; p2?: any; gridAxis?: ifcopenshell.EntityInstance; isSi?: boolean; } = {}): void {
  let { p1, p2, gridAxis, isSi = true, } = options;
  const existingCurve = gridAxis.AxisCurve;
  let points = V([p1, p2]);
  if (isSi) {
    const unitScale = calculateUnitScale(file);
    points = np.divide(points, unitScale);
  }
  const grid = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(file.getInverse(gridAxis)).filter((i: any) => i.isA("IfcGrid")));
  const gridMatrixI = np.linalg.inv(np.ascontiguousarray(getPlacement({ placement: grid.ObjectPlacement })));
  [p1, p2] = ifcSafeVectorType(npApplyMatrix(points, gridMatrixI));
  gridAxis.AxisCurve = file.create("IfcPolyline", [[file.create("IfcCartesianPoint", [p1.slice(0, 2)]), file.create("IfcCartesianPoint", [p2.slice(0, 2)])]]);
  if (existingCurve) {
    removeDeep2(file, existingCurve);
  }
}
