// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_parent_alignment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getParentAlignment(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const rel of alignment.Decomposes) {
    if (rel.RelatingObject.isA("IfcAlignment")) {
      return rel.RelatingObject;
    }
  }
  return null;
}
