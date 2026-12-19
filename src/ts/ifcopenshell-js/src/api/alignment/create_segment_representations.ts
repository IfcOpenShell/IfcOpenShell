// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_segment_representations.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getAxisSubcontext } from "../../api/alignment/get_axis_subcontext.js";
import { getBasisCurve } from "../../api/alignment/get_basis_curve.js";
import { getCurve } from "../../api/alignment/get_curve.js";
import { getComponents } from "../../util/element.js";
import { getRepresentationsIter } from "../../util/representation.js";

export function createSegmentRepresentations(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): void {
  const expectedType = "IfcAlignment";
  if (!(alignment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${alignment.isA()}'.`);
  }
  const axisGeomSubcontext = getAxisSubcontext(file);
  const representations = getRepresentationsIter(alignment);
  for (const representation of representations) {
    let curve = null;
    let nestedAlignment = null;
    if ((((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve2D")) || ((representation.RepresentationIdentifier === "FootPrint") && (representation.RepresentationType === "Curve2D")))) {
      curve = getBasisCurve(alignment);
      nestedAlignment = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(getComponents(alignment)).filter((c: any) => c.isA("IfcAlignmentHorizontal")));
    } else if (((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve3D"))) {
      curve = getCurve(alignment);
      nestedAlignment = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(getComponents(alignment)).filter((c: any) => c.isA("IfcAlignmentVertical")));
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
