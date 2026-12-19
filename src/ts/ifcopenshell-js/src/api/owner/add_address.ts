// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_address.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type ADDRESS_TYPE = "IfcPostalAddress" | "IfcTelecomAddress";

export function addAddress(file: ifcopenshell.File, assignedObject: ifcopenshell.EntityInstance, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcPostalAddress", } = options;
  const address = file.create(ifcClass, ["OFFICE"]);
  const addresses = (assignedObject.Addresses?.length > 0 ? Array.from<any>(assignedObject.Addresses) : []);
  addresses.push(address);
  assignedObject.Addresses = addresses;
  return address;
}
