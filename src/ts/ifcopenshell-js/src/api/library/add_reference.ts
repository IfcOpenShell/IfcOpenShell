// Transpiled from src/ifcopenshell-python/ifcopenshell/api/library/add_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addReference(file: ifcopenshell.File, library: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if ((file.schema() === "IFC2X3")) {
    const reference = file.create("IfcLibraryReference");
    const references = Array.from<any>((library.LibraryReference ?? []));
    references.push(reference);
    library.LibraryReference = references;
    return reference;
  }
  return file.create("IfcLibraryReference", { ReferencedLibrary: library });
}
