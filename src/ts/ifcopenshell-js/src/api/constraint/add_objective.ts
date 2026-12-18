// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/add_objective.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addObjective(file: ifcopenshell.File): ifcopenshell.EntityInstance {
  return file.create("IfcObjective", { ...({ "Name": "Unnamed", "ConstraintGrade": "NOTDEFINED", "ObjectiveQualifier": "NOTDEFINED" }) });
}
