// Transpiled from src/ifcopenshell-python/ifcopenshell/api/library/remove_library.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeLibrary(file: ifcopenshell.File, library: ifcopenshell.EntityInstance): void {
  let reference: any, rel: any, rels: any;
  if ((file.schema() !== "IFC2X3")) {
    rels = [];
    for (reference of new Set<any>(library.HasLibraryReferences)) {
      rels.push(...(reference.LibraryRefForObjects as any));
      file.remove(reference);
    }
    rels.push(...(library.LibraryInfoForObjects as any));
    file.remove(library);
  } else {
    for (reference of new Set<any>((library.LibraryReference ?? []))) {
      file.remove(reference);
    }
    file.remove(library);
    rels = file.byType("IfcRelAssociatesLibrary").filter((rel: any) => (rel.RelatingLibrary == null));
  }
  for (rel of rels) {
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
}
