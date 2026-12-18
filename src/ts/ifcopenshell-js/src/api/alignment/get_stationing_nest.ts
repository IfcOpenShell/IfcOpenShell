// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_stationing_nest.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getStationingNest(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (!(alignment.isA("IfcAlignment"))) {
    throw new Error(`Expected IfcAlignment, instead received ${alignment.isA()}`);
  }
  for (const nest of alignment.IsNestedBy) {
    for (const relatedObject of nest.RelatedObjects) {
      if (relatedObject.isA("IfcReferent")) {
        return nest;
      }
    }
  }
  return null;
}
