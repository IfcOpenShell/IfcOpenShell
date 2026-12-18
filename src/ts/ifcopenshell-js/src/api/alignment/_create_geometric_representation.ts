// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_create_geometric_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getAlignmentLayouts } from "../../api/alignment/get_alignment_layouts.js";
import { getAxisSubcontext } from "../../api/alignment/get_axis_subcontext.js";
import { getBasisCurve } from "../../api/alignment/get_basis_curve.js";
import { getChildAlignments } from "../../api/alignment/get_child_alignments.js";
import { assignRepresentation } from "../../api/geometry/assign_representation.js";

export function _createGeometricRepresentation(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): void {
  let baseCurve: any, compositeCurve: any, gradientCurve: any, representation: any, segmentedReferenceCurve: any;
  const expectedType = "IfcAlignment";
  if (!(alignment.isA(expectedType))) {
    throw new Error(`Expected ${expectedType} but got ${alignment.isA()}`);
  }
  const axisGeomSubcontext = getAxisSubcontext(file);
  const layouts = getAlignmentLayouts(alignment);
  const children = getChildAlignments(alignment);
  if (((layouts.length === 1) && (children.length === 0))) {
    if (!(layouts[0].isA("IfcAlignmentHorizontal"))) throw new Error("AssertionError: layouts[0].is_a");
    compositeCurve = file.create("IfcCompositeCurve", { Segments: [], SelfIntersect: false });
    representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve2D", Items: [compositeCurve] });
    assignRepresentation(file, alignment, representation);
  } else if (((layouts.length === 2) && (children.length === 0))) {
    if (!(layouts[0].isA("IfcAlignmentHorizontal"))) throw new Error("AssertionError: layouts[0].is_a");
    if (!(layouts[1].isA("IfcAlignmentVertical"))) throw new Error("AssertionError: layouts[1].is_a");
    compositeCurve = file.create("IfcCompositeCurve", { Segments: [], SelfIntersect: false });
    representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "FootPrint", RepresentationType: "Curve2D", Items: [compositeCurve] });
    assignRepresentation(file, alignment, representation);
    gradientCurve = file.create("IfcGradientCurve", { Segments: [], BaseCurve: compositeCurve, SelfIntersect: false });
    representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [gradientCurve] });
    assignRepresentation(file, alignment, representation);
  } else if (((layouts.length === 3) && (children.length === 0))) {
    if (!(layouts[0].isA("IfcAlignmentHorizontal"))) throw new Error("AssertionError: layouts[0].is_a");
    if (!(layouts[1].isA("IfcAlignmentVertical"))) throw new Error("AssertionError: layouts[1].is_a");
    if (!(layouts[2].isA("IfcAlignmentCant"))) throw new Error("AssertionError: layouts[2].is_a");
    compositeCurve = file.create("IfcCompositeCurve", { Segments: [], SelfIntersect: false });
    representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "FootPrint", RepresentationType: "Curve2D", Items: [compositeCurve] });
    assignRepresentation(file, alignment, representation);
    gradientCurve = file.create("IfcGradientCurve", { Segments: [], BaseCurve: compositeCurve, SelfIntersect: false });
    segmentedReferenceCurve = file.create("IfcSegmentedReferenceCurve", { Segments: [], BaseCurve: gradientCurve, SelfIntersect: false });
    representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [segmentedReferenceCurve] });
    assignRepresentation(file, alignment, representation);
  } else {
    compositeCurve = file.create("IfcCompositeCurve", { Segments: [], SelfIntersect: false });
    representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "FootPrint", RepresentationType: "Curve2D", Items: [compositeCurve] });
    assignRepresentation(file, alignment, representation);
  }
  for (const childAlignment of children) {
    childAlignment.ObjectPlacement = alignment.ObjectPlacement;
    const childLayouts = getAlignmentLayouts(childAlignment);
    if ((childLayouts.length === 1)) {
      if (!(childLayouts[0].isA("IfcAlignmentVertical"))) throw new Error("AssertionError: child_layouts[0].is_a");
      baseCurve = getBasisCurve(alignment);
      gradientCurve = file.create("IfcGradientCurve", { Segments: [], BaseCurve: baseCurve, SelfIntersect: false });
      representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [gradientCurve] });
      assignRepresentation(file, childAlignment, representation);
    } else if ((childLayouts.length === 2)) {
      if (!(childLayouts[0].isA("IfcAlignmentVertical"))) throw new Error("AssertionError: child_layouts[0].is_a");
      if (!(childLayouts[1].isA("IfcAlignmentCant"))) throw new Error("AssertionError: child_layouts[1].is_a");
      baseCurve = getBasisCurve(alignment);
      gradientCurve = file.create("IfcGradientCurve", { Segments: [], BaseCurve: baseCurve, SelfIntersect: false });
      segmentedReferenceCurve = file.create("IfcSegmentedReferenceCurve", { Segments: [], BaseCurve: gradientCurve, SelfIntersect: false });
      representation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Curve3D", Items: [segmentedReferenceCurve] });
      assignRepresentation(file, childAlignment, representation);
    } else {
      if (!(false)) throw new Error("AssertionError: False");
    }
  }
}
