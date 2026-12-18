// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_create_polyline_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_axis_subcontext from "../../api/alignment/get_axis_subcontext.js";
import * as api_geometry_assign_representation from "../../api/geometry/assign_representation.js";
import * as derived from "../../helpers/derived.js";

export function _createPolylineRepresentation(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance, points: Array<ifcopenshell.EntityInstance>): void {
  let placement: any, representationType: any;
  const expectedType = "IfcAlignment";
  if (!(alignment.isA(expectedType))) {
    throw new Error(`Expected ${expectedType} but got ${alignment.isA()}`);
  }
  const axisGeomSubcontext = api_alignment_get_axis_subcontext.getAxisSubcontext(file);
  if ((derived.dim(points[0]) === 3)) {
    placement = file.create("IfcLocalPlacement", { PlacementRelTo: null, RelativePlacement: file.create("IfcAxis2Placement3D", { Location: file.create("IfcCartesianPoint", { Coordinates: [0.0, 0.0, 0.0] }) }) });
    representationType = "Curve3D";
  } else {
    placement = file.create("IfcLocalPlacement", { PlacementRelTo: null, RelativePlacement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", { Coordinates: [0.0, 0.0] }) }) });
    representationType = "Curve2D";
  }
  const curve = file.create("IfcPolyLine", { Points: points });
  const representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: representationType, Items: [curve] });
  alignment.ObjectPlacement = placement;
  api_geometry_assign_representation.assignRepresentation(file, alignment, representation);
}
