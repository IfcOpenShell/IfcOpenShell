// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_segment_representations.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_axis_subcontext from "../../api/alignment/get_axis_subcontext.js";
import * as api_alignment_get_basis_curve from "../../api/alignment/get_basis_curve.js";
import * as api_alignment_get_curve from "../../api/alignment/get_curve.js";
import * as util_element from "../../util/element.js";
import * as util_representation from "../../util/representation.js";

export function createSegmentRepresentations(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): void {
  const expectedType = "IfcAlignment";
  if (!(alignment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${alignment.isA()}'.`);
  }
  const axisGeomSubcontext = api_alignment_get_axis_subcontext.getAxisSubcontext(file);
  const representations = util_representation.getRepresentationsIter(alignment);
  for (const representation of representations) {
    let curve = null;
    let nestedAlignment = null;
    if ((((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve2D")) || ((representation.RepresentationIdentifier === "FootPrint") && (representation.RepresentationType === "Curve2D")))) {
      curve = api_alignment_get_basis_curve.getBasisCurve(alignment);
      nestedAlignment = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(util_element.getComponents(alignment)).filter((c: any) => c.isA("IfcAlignmentHorizontal")));
    } else if (((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve3D"))) {
      curve = api_alignment_get_curve.getCurve(alignment);
      nestedAlignment = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(util_element.getComponents(alignment)).filter((c: any) => c.isA("IfcAlignmentVertical")));
    }
    const curveSegments = curve.Segments;
    const segments = nestedAlignment.IsNestedBy[0].RelatedObjects;
    for (const [curveSegment, alignmentSegment] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(curveSegments), Array.from<any>(segments))) {
      const axisRepresentation = file.create("IfcShapeRepresentation", { ContextOfItems: axisGeomSubcontext, RepresentationIdentifier: "Axis", RepresentationType: "Segment", Items: [curveSegment] });
      const product = file.create("IfcProductDefinitionShape", { Name: null, Description: null, Representations: [axisRepresentation] });
      alignmentSegment.ObjectPlacement = alignment.ObjectPlacement;
      alignmentSegment.Representation = product;
    }
  }
}
