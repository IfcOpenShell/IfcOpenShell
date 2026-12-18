// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/unassign_structural_analysis_model.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_group_unassign_group from "../../api/group/unassign_group.js";

export function unassignStructuralAnalysisModel(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, structuralAnalysisModel: ifcopenshell.EntityInstance): void {
  api_group_unassign_group.unassignGroup(file, products, structuralAnalysisModel);
}
