// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_alignment__add_zero_length_segment from "../../api/alignment/_add_zero_length_segment.js";
import * as api_alignment__create_geometric_representation from "../../api/alignment/_create_geometric_representation.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";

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
  api_nest_assign_object.assignObject(file, alignmentLayouts, alignment);
  if (includeGeometry) {
    api_alignment__create_geometric_representation._createGeometricRepresentation(file, alignment);
  }
  for (const layout of alignmentLayouts) {
    api_alignment__add_zero_length_segment._addZeroLengthSegment(file, layout);
  }
  const project = file.byType("IfcProject")[0];
  if (project) {
    api_aggregate_assign_object.assignObject(file, [alignment], project);
  }
  return alignment;
}
