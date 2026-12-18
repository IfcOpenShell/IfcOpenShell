// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_role.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeRole(file: ifcopenshell.File, role: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(role)) {
    if (["IfcOrganization", "IfcPerson", "IfcPersonAndOrganization"].includes(inverse.isA())) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.Roles, [role])) {
        inverse.Roles = null;
      }
    } else if (inverse.isA("IfcResourceLevelRelationship")) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedResourceObjects, [role])) {
        file.remove(inverse);
      }
    }
  }
  file.remove(role);
}
