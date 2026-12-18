// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/assign_structural_analysis_model.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_group_assign_group from "../../api/group/assign_group.js";

export function assignStructuralAnalysisModel(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, structuralAnalysisModel: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  return api_group_assign_group.assignGroup(file, products, structuralAnalysisModel);
}
