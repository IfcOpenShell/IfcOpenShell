// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_person.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_remove_address from "../../api/owner/remove_address.js";
import * as api_owner_remove_person_and_organisation from "../../api/owner/remove_person_and_organisation.js";
import * as api_owner_remove_role from "../../api/owner/remove_role.js";
import * as api_root_remove_product from "../../api/root/remove_product.js";

export function removePerson(file: ifcopenshell.File, person: ifcopenshell.EntityInstance): void {
  for (const role of (person.Roles ?? [])) {
    if ((file.getTotalInverses(role) === 1)) {
      api_owner_remove_role.removeRole(file, role);
    }
  }
  for (const address of (person.Addresses ?? [])) {
    if ((file.getTotalInverses(address) === 1)) {
      api_owner_remove_address.removeAddress(file, address);
    }
  }
  for (const inverse of file.getInverse(person)) {
    if (inverse.isA("IfcWorkControl")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.Creators, [person])) {
        inverse.Creators = null;
      }
    } else if (inverse.isA("IfcInventory")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.ResponsiblePersons, [person])) {
        if ((file.schema() === "IFC2X3")) {
          api_root_remove_product.removeProduct(file, inverse);
        }
      }
    } else if (inverse.isA("IfcDocumentInformation")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.Editors, [person])) {
        inverse.Editors = null;
      }
    } else if (inverse.isA("IfcPersonAndOrganization")) {
      api_owner_remove_person_and_organisation.removePersonAndOrganisation(file, inverse);
    } else if (inverse.isA("IfcActor")) {
      api_root_remove_product.removeProduct(file, inverse);
    } else if (inverse.isA("IfcResourceLevelRelationship")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedResourceObjects, [person])) {
        file.remove(inverse);
      }
    }
  }
  file.remove(person);
}
