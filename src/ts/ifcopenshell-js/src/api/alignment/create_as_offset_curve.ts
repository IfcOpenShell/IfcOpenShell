// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_as_offset_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject } from "../../api/aggregate/assign_object.js";
import { _createOffsetCurveRepresentation } from "../../api/alignment/_create_offset_curve_representation.js";

export function createAsOffsetCurve(file: ifcopenshell.File, name: string, offsets: Array<ifcopenshell.EntityInstance>, options: { startStation?: number; } = {}): ifcopenshell.EntityInstance {
  let { startStation = 0.0, } = options;
  const alignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), Name: name });
  _createOffsetCurveRepresentation(file, alignment, offsets);
  const project = file.byType("IfcProject")[0];
  if (project) {
    assignObject(file, [alignment], project);
  }
  return alignment;
}
