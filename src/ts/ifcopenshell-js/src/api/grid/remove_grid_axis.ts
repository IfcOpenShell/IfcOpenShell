// Transpiled from src/ifcopenshell-python/ifcopenshell/api/grid/remove_grid_axis.py by src/transpiler.

import * as ifcopenshell from "../../core.js";

import { removeDeep2 } from "../../util/element.js";

export function removeGridAxis(file: ifcopenshell.File, axis: ifcopenshell.EntityInstance): void {
  const axisCurve = axis.AxisCurve;
  file.remove(axis);
  removeDeep2(file, axisCurve);
}
