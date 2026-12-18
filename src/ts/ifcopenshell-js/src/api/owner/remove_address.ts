// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_address.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeAddress(file: ifcopenshell.File, address: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(address)) {
    if (["IfcOrganization", "IfcPerson"].includes(inverse.isA())) {
      if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.Addresses, [address])) {
        inverse.Addresses = null;
      }
    }
  }
  file.remove(address);
}
