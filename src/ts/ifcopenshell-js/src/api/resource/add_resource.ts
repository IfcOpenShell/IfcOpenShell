// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/add_resource.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject } from "../../api/nest/assign_object.js";
import { assignDeclaration } from "../../api/project/assign_declaration.js";
import { createEntity } from "../../api/root/create_entity.js";

export function addResource(file: ifcopenshell.File, options: { parentResource?: ifcopenshell.EntityInstance | null; ifcClass?: string; name?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { parentResource = null, ifcClass = "IfcCrewResource", name = null, predefinedType = "NOTDEFINED", } = options;
  const resource = createEntity(file, { ifcClass, predefinedType, name: (name || "Unnamed") });
  if (parentResource) {
    assignObject(file, [resource], parentResource);
  } else if ((file.schema() !== "IFC2X3")) {
    const context = file.byType("IfcContext")[0];
    assignDeclaration(file, [resource], context);
  }
  return resource;
}
