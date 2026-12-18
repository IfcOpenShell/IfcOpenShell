// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_analysis_model.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editStructuralAnalysisModel(file: ifcopenshell.File, structuralAnalysisModel: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (structuralAnalysisModel[name] = value);
  }
}
