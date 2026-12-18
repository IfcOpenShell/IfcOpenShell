// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/add_resource.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_project_assign_declaration from "../../api/project/assign_declaration.js";
import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addResource(file: ifcopenshell.File, options: { parentResource?: ifcopenshell.EntityInstance | null; ifcClass?: string; name?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { parentResource = null, ifcClass = "IfcCrewResource", name = null, predefinedType = "NOTDEFINED", } = options;
  const resource = api_root_create_entity.createEntity(file, { ifcClass, predefinedType, name: (name || "Unnamed") });
  if (parentResource) {
    api_nest_assign_object.assignObject(file, [resource], parentResource);
  } else if ((file.schema() !== "IFC2X3")) {
    const context = file.byType("IfcContext")[0];
    api_project_assign_declaration.assignDeclaration(file, [resource], context);
  }
  return resource;
}
