// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_get_cant_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_alignment from "../../api/alignment/get_alignment.js";

export function _getCantSegment(horizontalSegment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let layout: any;
  const expectedType = "IfcAlignmentSegment";
  if (!(horizontalSegment.isA(expectedType))) {
    throw new Error(`Expected ${expectedType} but got ${horizontalSegment.isA()}`);
  }
  if (!(horizontalSegment.DesignParameters.isA("IfcAlignmentHorizontalSegment"))) {
    throw new Error(`Expect DesignParameter to be IfcAlignmentHorizontal but got ${horizontalSegment.DesignParameters.isA()}`);
  }
  const horizontalLayout = horizontalSegment.Nests[0].RelatingObject;
  let index = 0;
  for (const segment of horizontalLayout.IsNestedBy[0].RelatedObjects) {
    if ((segment === horizontalSegment)) {
      break;
    } else {
      index += 1;
    }
  }
  let cantSegment = null;
  const nestsLayouts = horizontalLayout.Nests[0];
  for (layout of nestsLayouts.RelatedObjects) {
    if (layout.isA("IfcAlignmentCant")) {
      cantSegment = layout.IsNestedBy[0].RelatedObjects[index];
      break;
    }
  }
  if ((cantSegment == null)) {
    const alignment = api_alignment_get_alignment.getAlignment(horizontalLayout);
    if (!(alignment.IsDecomposedBy.length > 0)) {
      return null;
    }
    for (const childAlignment of alignment.IsDecomposedBy[0].RelatedObjects) {
      for (layout of childAlignment.Nests[0].RelatedObjects) {
        if (layout.isA("IfcAlignmentCant")) {
          cantSegment = layout.IsNestedBy[0].RelatedObjects[index];
          break;
        }
      }
      if (cantSegment) {
        break;
      }
    }
  }
  return cantSegment;
}
