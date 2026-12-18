// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/remove_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeReference(file: ifcopenshell.File, reference: ifcopenshell.EntityInstance): void {
  let rels: any;
  if ((file.schema() === "IFC2X3")) {
    rels = Array.from<any>(file.getInverse(reference)).filter((r: any) => r.isA("IfcRelAssociatesDocument"));
  } else {
    rels = reference.DocumentRefForObjects;
  }
  for (const rel of rels) {
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  file.remove(reference);
}
