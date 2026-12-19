// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_role.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addRole(file: ifcopenshell.File, assignedObject: ifcopenshell.EntityInstance, options: { role?: string; } = {}): ifcopenshell.EntityInstance {
  let { role = "ARCHITECT", } = options;
  const element = file.create("IfcActorRole", { Role: "ARCHITECT" });
  if (role) {
    try {
      element.Role = role;
    } catch (error) {
      element.Role = "USERDEFINED";
      element.UserDefinedRole = role;
    }
  }
  const roles = (assignedObject.Roles?.length > 0 ? Array.from<any>(assignedObject.Roles) : []);
  roles.push(element);
  assignedObject.Roles = roles;
  return element;
}
