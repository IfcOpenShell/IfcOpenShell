// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_item_axis.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";

export function editStructuralItemAxis(file: ifcopenshell.File, structuralItem: ifcopenshell.EntityInstance, options: { axis?: Array<number> | any | np.NDArray; } = {}): void {
  let { axis = [0.0, 0.0, 1.0], } = options;
  let axisDir: any;
  if (((axisDir = structuralItem.Axis) && (file.getTotalInverses(axisDir) === 1))) {
    file.remove(axisDir);
  }
  structuralItem.Axis = file.create("IfcDirection", [util_shape_builder.ifcSafeVectorType(axis)]);
}
