// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/add_system.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { createOwnerHistory } from "../../api/owner/create_owner_history.js";

export function addSystem(file: ifcopenshell.File, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcDistributionSystem", } = options;
  ifcClass = ifcClass;
  if (((file.schema() === "IFC2X3") && (ifcClass === "IfcDistributionSystem"))) {
    ifcClass = "IfcSystem";
  }
  return file.create(ifcClass, { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": createOwnerHistory(file), "Name": "Unnamed" }) });
}
