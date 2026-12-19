// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/assign_structural_load_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function assignStructuralLoadGroup(file: ifcopenshell.File, loadGroups: Array<ifcopenshell.EntityInstance>, structuralAnalysisModel: ifcopenshell.EntityInstance): void {
  const loadedBy = Array.from<any>((structuralAnalysisModel.LoadedBy ?? []));
  loadedBy.push(...(Array.from<any>(loadGroups).filter((g: any) => !loadedBy.includes(g)) as any));
  structuralAnalysisModel.LoadedBy = ((loadedBy.length > 0) ? loadedBy : null);
}
