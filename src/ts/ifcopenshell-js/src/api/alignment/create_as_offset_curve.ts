// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_as_offset_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_alignment__create_offset_curve_representation from "../../api/alignment/_create_offset_curve_representation.js";

export function createAsOffsetCurve(file: ifcopenshell.File, name: string, offsets: Array<ifcopenshell.EntityInstance>, options: { startStation?: number; } = {}): ifcopenshell.EntityInstance {
  let { startStation = 0.0, } = options;
  const alignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), Name: name });
  api_alignment__create_offset_curve_representation._createOffsetCurveRepresentation(file, alignment, offsets);
  const project = file.byType("IfcProject")[0];
  if (project) {
    api_aggregate_assign_object.assignObject(file, [alignment], project);
  }
  return alignment;
}
