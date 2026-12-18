// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/connect_path.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as util_element from "../../util/element.js";

export function connectPath(file: ifcopenshell.File, relatingElement: ifcopenshell.EntityInstance, relatedElement: ifcopenshell.EntityInstance, options: { relatingConnection?: string; relatedConnection?: string; description?: string; connectionGeometry?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { relatingConnection = "NOTDEFINED", relatedConnection = "NOTDEFINED", description = null, connectionGeometry = null, } = options;
  let incompatibleConnections: any, rel: any;
  incompatibleConnections = [];
  for (rel of relatingElement.ConnectedTo) {
    if (!(rel.isA("IfcRelConnectsPathElements"))) {
      continue;
    }
    if ((rel.RelatedElement === relatedElement)) {
      incompatibleConnections.push(rel);
    } else if ((["ATSTART", "ATEND"].includes(rel.RelatingConnectionType) && (rel.RelatingConnectionType === relatingConnection))) {
      incompatibleConnections.push(rel);
    }
  }
  for (rel of relatingElement.ConnectedFrom) {
    if (!(rel.isA("IfcRelConnectsPathElements"))) {
      continue;
    }
    if ((["ATSTART", "ATEND"].includes(rel.RelatedConnectionType) && (rel.RelatedConnectionType === relatingConnection))) {
      incompatibleConnections.push(rel);
    }
  }
  for (rel of relatedElement.ConnectedFrom) {
    if (!(rel.isA("IfcRelConnectsPathElements"))) {
      continue;
    }
    if ((["ATSTART", "ATEND"].includes(rel.RelatedConnectionType) && (rel.RelatedConnectionType === relatedConnection))) {
      incompatibleConnections.push(rel);
    }
  }
  for (rel of relatedElement.ConnectedTo) {
    if (!(rel.isA("IfcRelConnectsPathElements"))) {
      continue;
    }
    if ((rel.RelatedElement === relatingElement)) {
      incompatibleConnections.push(rel);
    } else if ((["ATSTART", "ATEND"].includes(rel.RelatingConnectionType) && (rel.RelatingConnectionType === relatedConnection))) {
      incompatibleConnections.push(rel);
    }
  }
  if (incompatibleConnections.length > 0) {
    for (const connection of new Set<any>(incompatibleConnections)) {
      const history = connection.OwnerHistory;
      file.remove(connection);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  return file.create("IfcRelConnectsPathElements", { ...[ifcopenshell.guid.new()], OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), Description: description, ConnectionGeometry: connectionGeometry, RelatingElement: relatingElement, RelatedElement: relatedElement, RelatingConnectionType: relatingConnection, RelatedConnectionType: relatedConnection, RelatingPriorities: [], RelatedPriorities: [] });
}
