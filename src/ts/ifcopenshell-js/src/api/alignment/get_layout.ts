// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_layout.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getLayout(segment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (!(segment.isA("IfcAlignmentSegment"))) {
    throw new Error(`Expected entity type to be IfcAlignmentSegment, instead received ${segment.isA()}`);
  }
  let layout = null;
  const nests = segment.Nests;
  if (nests.length > 0) {
    layout = nests[0].RelatingObject;
  }
  return layout;
}
