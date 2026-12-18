// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_analysis_model.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeStructuralAnalysisModel(file: ifcopenshell.File, structuralAnalysisModel: ifcopenshell.EntityInstance): void {
  let history: any;
  for (const rel of [...(structuralAnalysisModel.IsGroupedBy ?? []), ...(structuralAnalysisModel.ServicesBuildings ?? [])]) {
    history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  history = structuralAnalysisModel.OwnerHistory;
  file.remove(structuralAnalysisModel);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
