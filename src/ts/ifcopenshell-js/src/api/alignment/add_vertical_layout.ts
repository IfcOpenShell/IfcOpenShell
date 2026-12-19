// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/add_vertical_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject as aggregateAssignObject } from "../../api/aggregate/assign_object.js";
import { _addZeroLengthSegment } from "../../api/alignment/_add_zero_length_segment.js";
import { getAxisSubcontext } from "../../api/alignment/get_axis_subcontext.js";
import { getBasisCurve } from "../../api/alignment/get_basis_curve.js";
import { assignRepresentation } from "../../api/geometry/assign_representation.js";
import { unassignRepresentation } from "../../api/geometry/unassign_representation.js";
import { assignObject as nestAssignObject } from "../../api/nest/assign_object.js";
import { unassignObject } from "../../api/nest/unassign_object.js";
import { getComponents, getDecomposition } from "../../util/element.js";
import { getRepresentationsIter } from "../../util/representation.js";

export function _moveVerticalLayoutToChildAlignment(file: ifcopenshell.File, parentAlignment: ifcopenshell.EntityInstance, verticalLayout: ifcopenshell.EntityInstance): any {
  unassignObject(file, [verticalLayout]);
  const childAlignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), Name: `Child of ${parentAlignment.Name}` });
  nestAssignObject(file, [verticalLayout], childAlignment);
  aggregateAssignObject(file, [childAlignment], parentAlignment);
  const baseCurve = getBasisCurve(parentAlignment);
  if (baseCurve) {
    const representations = getRepresentationsIter(parentAlignment);
    for (const representation of representations) {
      if (((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve3D"))) {
        unassignRepresentation(file, parentAlignment, representation);
        assignRepresentation(file, childAlignment, representation);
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
  const childAlignments = Array.from<any>(getDecomposition(parentAlignment)).filter((c: any) => c.isA("IfcAlignment"));
  const verticalLayoutsNestingAlignment = getComponents(parentAlignment).filter((c: any) => c.isA("IfcAlignmentVertical"));
  if (!(((verticalLayoutsNestingAlignment.length === 0) || (verticalLayoutsNestingAlignment.length === 1)))) throw new Error("AssertionError: len(vertical_layouts_nesting_alignment) == 0 or len(vertical_layouts_nesting_alignment) == 1");
  for (const verticalLayoutNestingAlignment of verticalLayoutsNestingAlignment) {
    _moveVerticalLayoutToChildAlignment(file, parentAlignment, verticalLayoutNestingAlignment);
  }
  if (((childAlignments.length === 0) && (verticalLayoutsNestingAlignment.length === 0))) {
    nestAssignObject(file, [verticalLayout], parentAlignment);
    baseCurve = getBasisCurve(parentAlignment);
    gradientCurve = file.create("IfcGradientCurve", { Segments: [], SelfIntersect: false, BaseCurve: baseCurve, EndPoint: null });
    const representations = getRepresentationsIter(parentAlignment);
    for (const representation of representations) {
      if (((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve2D"))) {
        representation.RepresentationIdentifier = "FootPrint";
        break;
      }
    }
    axisGeomSubcontext = getAxisSubcontext(file);
    axis3dShapeRepresentation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [gradientCurve] });
    assignRepresentation(file, parentAlignment, axis3dShapeRepresentation);
  } else {
    const childAlignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: null, Name: `Child of ${parentAlignment.Name}`, Description: null, ObjectType: null, ObjectPlacement: null, Representation: null, PredefinedType: null });
    aggregateAssignObject(file, [childAlignment], parentAlignment);
    nestAssignObject(file, [verticalLayout], childAlignment);
    childAlignment.ObjectPlacement = parentAlignment.ObjectPlacement;
    baseCurve = getBasisCurve(parentAlignment);
    gradientCurve = file.create("IfcGradientCurve", { Segments: [], SelfIntersect: false, BaseCurve: baseCurve, EndPoint: null });
    axisGeomSubcontext = getAxisSubcontext(file);
    axis3dShapeRepresentation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [gradientCurve] });
    assignRepresentation(file, childAlignment, axis3dShapeRepresentation);
  }
  _addZeroLengthSegment(file, verticalLayout);
  return verticalLayout;
}
