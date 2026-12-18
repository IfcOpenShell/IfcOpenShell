// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/unassign_from_building.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignFromBuilding(file: ifcopenshell.File, structuralAnalysisModel: ifcopenshell.EntityInstance, building: ifcopenshell.EntityInstance): void {
  for (const rel of (structuralAnalysisModel.ServicesBuildings ?? [])) {
    if (!rel.RelatedBuildings.includes(building)) {
      continue;
    }
    const relatedBuildings = rel.RelatedBuildings.filter((b: any) => (b !== building));
    if (relatedBuildings.length > 0) {
      rel.RelatedBuildings = relatedBuildings;
      api_owner_update_owner_history.updateOwnerHistory(file, rel);
    } else {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
}
