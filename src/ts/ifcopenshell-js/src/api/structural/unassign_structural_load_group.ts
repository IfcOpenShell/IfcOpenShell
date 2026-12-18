// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/unassign_structural_load_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function unassignStructuralLoadGroup(file: ifcopenshell.File, loadGroups: Array<ifcopenshell.EntityInstance>, structuralAnalysisModel: ifcopenshell.EntityInstance): void {
  const loadedBy = (structuralAnalysisModel.LoadedBy ?? []).filter((g: any) => !loadGroups.includes(g));
  structuralAnalysisModel.LoadedBy = ((loadedBy.length > 0) ? loadedBy : null);
}
