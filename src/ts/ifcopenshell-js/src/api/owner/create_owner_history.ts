// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/create_owner_history.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getApplication, getUser } from "../../api/owner/settings.js";

export function createOwnerHistory(file: ifcopenshell.File): ifcopenshell.EntityInstance | null {
  const user = getUser(file);
  if (((file.schema() !== "IFC2X3") && !(user))) {
    return null;
  }
  const application = getApplication(file);
  if (((file.schema() !== "IFC2X3") && !(application))) {
    return null;
  }
  return file.create("IfcOwnerHistory", { OwningUser: user, OwningApplication: application, State: "READWRITE", ChangeAction: "ADDED", LastModifiedDate: Math.trunc(Number((Date.now() / 1000))), LastModifyingUser: user, LastModifyingApplication: application, CreationDate: Math.trunc(Number((Date.now() / 1000))) });
}
