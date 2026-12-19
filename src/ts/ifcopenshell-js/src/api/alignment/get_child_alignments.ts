// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_child_alignments.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function getChildAlignments(alignment: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const children = [];
  for (const rel of alignment.IsDecomposedBy) {
    for (const child of rel.RelatedObjects) {
      if (child.isA("IfcAlignment")) {
        children.push(child);
      }
    }
  }
  return children;
}
