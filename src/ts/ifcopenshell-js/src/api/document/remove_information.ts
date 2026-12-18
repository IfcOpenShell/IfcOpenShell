// Transpiled from src/ifcopenshell-python/ifcopenshell/api/document/remove_information.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_document_remove_reference from "../../api/document/remove_reference.js";
import * as util_element from "../../util/element.js";

export function removeInformation(file: ifcopenshell.File, information: ifcopenshell.EntityInstance): void {
  let references: any, rel: any, rels: any;
  if ((file.schema() === "IFC2X3")) {
    references = (information.DocumentReferences ?? []);
  } else {
    references = information.HasDocumentReferences;
  }
  for (const reference of references) {
    api_document_remove_reference.removeReference(file, reference);
  }
  for (rel of (information.IsPointer ?? [])) {
    for (const info of rel.RelatedDocuments) {
      removeInformation(file, info);
    }
  }
  for (rel of (information.IsPointedTo ?? [])) {
    if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(rel.RelatedDocuments, [information])) {
      file.remove(rel);
    }
  }
  if ((file.schema() === "IFC2X3")) {
    rels = file.byType("IfcRelAssociatesDocument").filter((r: any) => (r.RelatingDocument === information));
  } else {
    rels = information.DocumentInfoForObjects;
  }
  for (rel of rels) {
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  file.remove(information);
}
