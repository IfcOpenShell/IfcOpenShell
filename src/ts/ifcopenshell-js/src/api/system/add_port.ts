// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/add_port.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";
import * as api_system_assign_port from "../../api/system/assign_port.js";

export function addPort(file: ifcopenshell.File, options: { element?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { element = null, } = options;
  const port = api_root_create_entity.createEntity(file, { ifcClass: "IfcDistributionPort" });
  if (element) {
    api_system_assign_port.assignPort(file, element, port);
  }
  return port;
}
