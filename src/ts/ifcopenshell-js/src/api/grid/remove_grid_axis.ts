// Transpiled from src/ifcopenshell-python/ifcopenshell/api/grid/remove_grid_axis.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeGridAxis(file: ifcopenshell.File, axis: ifcopenshell.EntityInstance): void {
  const axisCurve = axis.AxisCurve;
  file.remove(axis);
  util_element.removeDeep2(file, axisCurve);
}
