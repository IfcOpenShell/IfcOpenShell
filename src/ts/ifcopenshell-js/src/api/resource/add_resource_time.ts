// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/add_resource_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addResourceTime(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const resourceTime = file.create("IfcResourceTime");
  resource.Usage = resourceTime;
  return resourceTime;
}
