// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject as aggregateAssignObject } from "../../api/aggregate/assign_object.js";
import { _addZeroLengthSegment } from "../../api/alignment/_add_zero_length_segment.js";
import { _createGeometricRepresentation } from "../../api/alignment/_create_geometric_representation.js";
import { assignObject as nestAssignObject } from "../../api/nest/assign_object.js";

export function create(file: ifcopenshell.File, name: string, options: { includeVertical?: boolean; includeCant?: boolean; includeGeometry?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { includeVertical = false, includeCant = false, includeGeometry = true, } = options;
  const alignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), Name: name, ObjectPlacement: file.create("IfcLocalPlacement", { PlacementRelTo: null, RelativePlacement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", { Coordinates: [0.0, 0.0] }) }) }) });
  const alignmentLayouts = [];
  alignmentLayouts.push(file.create("IfcAlignmentHorizontal", { GlobalId: ifcopenshell.guid.new() }));
  if (includeVertical) {
    alignmentLayouts.push(file.create("IfcAlignmentVertical", { GlobalId: ifcopenshell.guid.new() }));
  }
  if (includeCant) {
    alignmentLayouts.push(file.create("IfcAlignmentCant", { GlobalId: ifcopenshell.guid.new(), RailHeadDistance: 1.0 }));
  }
  nestAssignObject(file, alignmentLayouts, alignment);
  if (includeGeometry) {
    _createGeometricRepresentation(file, alignment);
  }
  for (const layout of alignmentLayouts) {
    _addZeroLengthSegment(file, layout);
  }
  const project = file.byType("IfcProject")[0];
  if (project) {
    aggregateAssignObject(file, [alignment], project);
  }
  return alignment;
}
