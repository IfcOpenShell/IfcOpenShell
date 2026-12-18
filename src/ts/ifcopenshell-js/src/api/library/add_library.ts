// Transpiled from src/ifcopenshell-python/ifcopenshell/api/library/add_library.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addLibrary(file: ifcopenshell.File, name: string): ifcopenshell.EntityInstance {
  return file.create("IfcLibraryInformation", { Name: name });
}
