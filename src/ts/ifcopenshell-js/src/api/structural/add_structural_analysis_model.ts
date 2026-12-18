// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_analysis_model.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { createEntity } from "../../api/root/create_entity.js";

export function addStructuralAnalysisModel(file: ifcopenshell.File): ifcopenshell.EntityInstance {
  return createEntity(file, { ifcClass: "IfcStructuralAnalysisModel", predefinedType: "LOADING_3D" });
}
