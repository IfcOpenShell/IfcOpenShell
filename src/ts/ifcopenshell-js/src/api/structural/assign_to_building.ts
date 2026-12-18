// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/assign_to_building.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";

export function assignToBuilding(file: ifcopenshell.File, structuralAnalysisModel: ifcopenshell.EntityInstance, building: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const rel of (structuralAnalysisModel.ServicesBuildings ?? [])) {
    if (rel.RelatedBuildings.includes(building)) {
      return rel;
    }
    rel.RelatedBuildings = [...Array.from<any>(rel.RelatedBuildings), ...[building]];
    return rel;
  }
  return file.create("IfcRelServicesBuildings", { ...[ifcopenshell.guid.new()], OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), RelatingSystem: structuralAnalysisModel, RelatedBuildings: [building] });
}
