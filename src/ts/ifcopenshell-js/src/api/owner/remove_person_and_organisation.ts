// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_person_and_organisation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_remove_product from "../../api/root/remove_product.js";

export function removePersonAndOrganisation(file: ifcopenshell.File, personAndOrganisation: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(personAndOrganisation)) {
    if (inverse.isA("IfcDocumentInformation")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.Editors, [personAndOrganisation])) {
        inverse.Editors = null;
      }
    } else if (inverse.isA("IfcActor")) {
      api_root_remove_product.removeProduct(file, inverse);
    } else if (inverse.isA("IfcResourceLevelRelationship")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedResourceObjects, [personAndOrganisation])) {
        file.remove(inverse);
      }
    } else if (inverse.isA("IfcOwnerHistory")) {
      file.remove(inverse);
    }
  }
  file.remove(personAndOrganisation);
}
