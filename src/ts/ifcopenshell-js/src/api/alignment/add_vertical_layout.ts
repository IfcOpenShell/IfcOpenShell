// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/add_vertical_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_alignment__add_zero_length_segment from "../../api/alignment/_add_zero_length_segment.js";
import * as api_alignment_get_axis_subcontext from "../../api/alignment/get_axis_subcontext.js";
import * as api_alignment_get_basis_curve from "../../api/alignment/get_basis_curve.js";
import * as api_geometry_assign_representation from "../../api/geometry/assign_representation.js";
import * as api_geometry_unassign_representation from "../../api/geometry/unassign_representation.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_nest_unassign_object from "../../api/nest/unassign_object.js";
import * as util_element from "../../util/element.js";
import * as util_representation from "../../util/representation.js";

export function _moveVerticalLayoutToChildAlignment(file: ifcopenshell.File, parentAlignment: ifcopenshell.EntityInstance, verticalLayout: ifcopenshell.EntityInstance): any {
  api_nest_unassign_object.unassignObject(file, [verticalLayout]);
  const childAlignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), Name: `Child of ${parentAlignment.Name}` });
  api_nest_assign_object.assignObject(file, [verticalLayout], childAlignment);
  api_aggregate_assign_object.assignObject(file, [childAlignment], parentAlignment);
  const baseCurve = api_alignment_get_basis_curve.getBasisCurve(parentAlignment);
  if (baseCurve) {
    const representations = util_representation.getRepresentationsIter(parentAlignment);
    for (const representation of representations) {
      if (((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve3D"))) {
        api_geometry_unassign_representation.unassignRepresentation(file, parentAlignment, representation);
        api_geometry_assign_representation.assignRepresentation(file, childAlignment, representation);
        childAlignment.ObjectPlacement = parentAlignment.ObjectPlacement;
        break;
      }
    }
  }
  return null;
}

export function addVerticalLayout(file: ifcopenshell.File, parentAlignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let axis3dShapeRepresentation: any, axisGeomSubcontext: any, baseCurve: any, gradientCurve: any;
  const verticalLayout = file.create("IfcAlignmentVertical", { GlobalId: ifcopenshell.guid.new() });
  const childAlignments = Array.from<any>(util_element.getDecomposition(parentAlignment)).filter((c: any) => c.isA("IfcAlignment"));
  const verticalLayoutsNestingAlignment = util_element.getComponents(parentAlignment).filter((c: any) => c.isA("IfcAlignmentVertical"));
  if (!(((verticalLayoutsNestingAlignment.length === 0) || (verticalLayoutsNestingAlignment.length === 1)))) throw new Error("AssertionError: len(vertical_layouts_nesting_alignment) == 0 or len(vertical_layouts_nesting_alignment) == 1");
  for (const verticalLayoutNestingAlignment of verticalLayoutsNestingAlignment) {
    _moveVerticalLayoutToChildAlignment(file, parentAlignment, verticalLayoutNestingAlignment);
  }
  if (((childAlignments.length === 0) && (verticalLayoutsNestingAlignment.length === 0))) {
    api_nest_assign_object.assignObject(file, [verticalLayout], parentAlignment);
    baseCurve = api_alignment_get_basis_curve.getBasisCurve(parentAlignment);
    gradientCurve = file.create("IfcGradientCurve", { Segments: [], SelfIntersect: false, BaseCurve: baseCurve, EndPoint: null });
    const representations = util_representation.getRepresentationsIter(parentAlignment);
    for (const representation of representations) {
      if (((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve2D"))) {
        representation.RepresentationIdentifier = "FootPrint";
        break;
      }
    }
    axisGeomSubcontext = api_alignment_get_axis_subcontext.getAxisSubcontext(file);
    axis3dShapeRepresentation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [gradientCurve] });
    api_geometry_assign_representation.assignRepresentation(file, parentAlignment, axis3dShapeRepresentation);
  } else {
    const childAlignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: null, Name: `Child of ${parentAlignment.Name}`, Description: null, ObjectType: null, ObjectPlacement: null, Representation: null, PredefinedType: null });
    api_aggregate_assign_object.assignObject(file, [childAlignment], parentAlignment);
    api_nest_assign_object.assignObject(file, [verticalLayout], childAlignment);
    childAlignment.ObjectPlacement = parentAlignment.ObjectPlacement;
    baseCurve = api_alignment_get_basis_curve.getBasisCurve(parentAlignment);
    gradientCurve = file.create("IfcGradientCurve", { Segments: [], SelfIntersect: false, BaseCurve: baseCurve, EndPoint: null });
    axisGeomSubcontext = api_alignment_get_axis_subcontext.getAxisSubcontext(file);
    axis3dShapeRepresentation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [gradientCurve] });
    api_geometry_assign_representation.assignRepresentation(file, childAlignment, axis3dShapeRepresentation);
  }
  api_alignment__add_zero_length_segment._addZeroLengthSegment(file, verticalLayout);
  return verticalLayout;
}
