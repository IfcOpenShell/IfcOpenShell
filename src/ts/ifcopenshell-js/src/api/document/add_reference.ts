// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/add_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addReference(file: ifcopenshell.File, information: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if ((file.schema() === "IFC2X3")) {
    const reference = file.create("IfcDocumentReference", { ItemReference: "X" });
    if (information) {
      const references = Array.from<any>((information.DocumentReferences ?? []));
      references.push(reference);
      information.DocumentReferences = references;
    }
    return reference;
  }
  return file.create("IfcDocumentReference", { ReferencedDocument: information, Identification: "X" });
}
