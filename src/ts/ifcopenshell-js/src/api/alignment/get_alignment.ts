// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_alignment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getAlignment(layout: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let alignment = null;
  for (const nest of layout.Nests) {
    if (nest.RelatingObject.isA("IfcAlignment")) {
      alignment = nest.RelatingObject;
      break;
    }
  }
  return alignment;
}
