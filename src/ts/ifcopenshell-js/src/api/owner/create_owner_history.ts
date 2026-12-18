// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/create_owner_history.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_settings from "../../api/owner/settings.js";

export function createOwnerHistory(file: ifcopenshell.File): ifcopenshell.EntityInstance | null {
  const user = api_owner_settings.getUser(file);
  if (((file.schema() !== "IFC2X3") && !(user))) {
    return null;
  }
  const application = api_owner_settings.getApplication(file);
  if (((file.schema() !== "IFC2X3") && !(application))) {
    return null;
  }
  return file.create("IfcOwnerHistory", { OwningUser: user, OwningApplication: application, State: "READWRITE", ChangeAction: "ADDED", LastModifiedDate: Math.trunc(Number((Date.now() / 1000))), LastModifyingUser: user, LastModifyingApplication: application, CreationDate: Math.trunc(Number((Date.now() / 1000))) });
}
