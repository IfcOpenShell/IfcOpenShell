// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/copy_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignRepresentation } from "../../api/geometry/assign_representation.js";
import { removeRepresentation } from "../../api/geometry/remove_representation.js";
import { unassignRepresentation } from "../../api/geometry/unassign_representation.js";
import { copyDeep } from "../../util/element.js";
import { getRepresentation } from "../../util/representation.js";

export function copyRepresentation(file: ifcopenshell.File, source: ifcopenshell.EntityInstance, target: ifcopenshell.EntityInstance, options: { contextIdentifier?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { contextIdentifier = "Body", } = options;
  const sourceRep = getRepresentation(source, "Model", { subcontext: contextIdentifier });
  if ((sourceRep == null)) {
    return null;
  }
  const newRep = copyDeep(file, sourceRep, { exclude: ["IfcGeometricRepresentationContext"] });
  const existingRep = getRepresentation(target, "Model", { subcontext: contextIdentifier });
  if (existingRep) {
    unassignRepresentation(file, target, existingRep);
    removeRepresentation(file, existingRep);
  }
  assignRepresentation(file, target, newRep);
  return newRep;
}
