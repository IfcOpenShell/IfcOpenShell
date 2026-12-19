// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/add_port.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { createEntity } from "../../api/root/create_entity.js";
import { assignPort } from "../../api/system/assign_port.js";

export function addPort(file: ifcopenshell.File, options: { element?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { element = null, } = options;
  const port = createEntity(file, { ifcClass: "IfcDistributionPort" });
  if (element) {
    assignPort(file, element, port);
  }
  return port;
}
