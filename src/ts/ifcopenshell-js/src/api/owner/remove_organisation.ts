// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_organisation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_remove_address from "../../api/owner/remove_address.js";
import * as api_owner_remove_application from "../../api/owner/remove_application.js";
import * as api_owner_remove_person_and_organisation from "../../api/owner/remove_person_and_organisation.js";
import * as api_owner_remove_role from "../../api/owner/remove_role.js";
import * as api_root_remove_product from "../../api/root/remove_product.js";

export function removeOrganisation(file: ifcopenshell.File, organisation: ifcopenshell.EntityInstance): void {
  for (const role of (organisation.Roles ?? [])) {
    if ((file.getTotalInverses(role) === 1)) {
      api_owner_remove_role.removeRole(file, role);
    }
  }
  for (const address of (organisation.Addresses ?? [])) {
    if ((file.getTotalInverses(address) === 1)) {
      api_owner_remove_address.removeAddress(file, address);
    }
  }
  for (const inverse of file.getInverse(organisation)) {
    if (inverse.isA("IfcOrganizationRelationship")) {
      if ((inverse.RelatingOrganization === organisation)) {
        file.remove(inverse);
      } else if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedOrganizations, [organisation])) {
        file.remove(inverse);
      }
    } else if (inverse.isA("IfcDocumentInformation")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.Editors, [organisation])) {
        inverse.Editors = null;
      }
    } else if (inverse.isA("IfcPersonAndOrganization")) {
      api_owner_remove_person_and_organisation.removePersonAndOrganisation(file, inverse);
    } else if (inverse.isA("IfcActor")) {
      api_root_remove_product.removeProduct(file, inverse);
    } else if ((inverse.isA("IfcResourceLevelRelationship") && !(inverse.isA("IfcOrganizationRelationship")))) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedResourceObjects, [organisation])) {
        file.remove(inverse);
      }
    } else if (inverse.isA("IfcApplication")) {
      api_owner_remove_application.removeApplication(file, inverse);
    }
  }
  file.remove(organisation);
}
