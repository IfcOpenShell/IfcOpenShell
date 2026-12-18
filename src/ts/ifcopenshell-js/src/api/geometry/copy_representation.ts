// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/copy_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_assign_representation from "../../api/geometry/assign_representation.js";
import * as api_geometry_remove_representation from "../../api/geometry/remove_representation.js";
import * as api_geometry_unassign_representation from "../../api/geometry/unassign_representation.js";
import * as util_element from "../../util/element.js";
import * as util_representation from "../../util/representation.js";

export function copyRepresentation(file: ifcopenshell.File, source: ifcopenshell.EntityInstance, target: ifcopenshell.EntityInstance, options: { contextIdentifier?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { contextIdentifier = "Body", } = options;
  const sourceRep = util_representation.getRepresentation(source, "Model", { subcontext: contextIdentifier });
  if ((sourceRep == null)) {
    return null;
  }
  const newRep = util_element.copyDeep(file, sourceRep, { exclude: ["IfcGeometricRepresentationContext"] });
  const existingRep = util_representation.getRepresentation(target, "Model", { subcontext: contextIdentifier });
  if (existingRep) {
    api_geometry_unassign_representation.unassignRepresentation(file, target, existingRep);
    api_geometry_remove_representation.removeRepresentation(file, existingRep);
  }
  api_geometry_assign_representation.assignRepresentation(file, target, newRep);
  return newRep;
}
