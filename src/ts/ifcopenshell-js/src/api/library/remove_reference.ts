// Transpiled from src/ifcopenshell-python/ifcopenshell/api/library/remove_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeReference(file: ifcopenshell.File, reference: ifcopenshell.EntityInstance): void {
  let rel: any, rels: any;
  if ((file.schema() !== "IFC2X3")) {
    rels = reference.LibraryRefForObjects;
  } else {
    rels = file.byType("IfcRelAssociatesLibrary").filter((rel: any) => (rel.RelatingLibrary === reference));
  }
  for (rel of rels) {
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  file.remove(reference);
}
