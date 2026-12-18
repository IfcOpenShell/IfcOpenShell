// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/add_information.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";

export function addInformation(file: ifcopenshell.File, options: { parent?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { parent = null, } = options;
  const idAttribute = ((file.schema() === "IFC2X3") ? "DocumentId" : "Identification");
  const information = file.create("IfcDocumentInformation", { ...({ [idAttribute]: "X", "Name": "Unnamed" }) });
  if ((!(parent) && !((parent = ((r: IteratorResult<any>) => (r.done ? null : r.value))(file.byType("IfcProject")[Symbol.iterator]().next()))))) {
    throw new Error("IfcProject is not found.");
  }
  if ((parent.isA("IfcProject") || parent.isA("IfcContext"))) {
    file.create("IfcRelAssociatesDocument", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatingDocument: information, RelatedObjects: [parent] });
  } else if (parent.isA("IfcDocumentInformation")) {
    if (parent.IsPointer.length > 0) {
      const rel = parent.IsPointer[0];
      const documents = new Set<any>(rel.RelatedDocuments);
      documents.add(information);
      rel.RelatedDocuments = Array.from<any>(documents);
    } else {
      file.create("IfcDocumentInformationRelationship", { RelatingDocument: parent, RelatedDocuments: [information] });
    }
  }
  return information;
}
