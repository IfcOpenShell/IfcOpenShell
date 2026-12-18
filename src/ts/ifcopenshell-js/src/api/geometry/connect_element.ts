// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/connect_element.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as util_element from "../../util/element.js";

export function connectElement(file: ifcopenshell.File, relatingElement: ifcopenshell.EntityInstance, relatedElement: ifcopenshell.EntityInstance, options: { description?: string; } = {}): ifcopenshell.EntityInstance {
  let { description = null, } = options;
  let rel: any;
  const incompatibleConnections = [];
  for (rel of relatingElement.ConnectedFrom) {
    if (((rel.isA() === "IfcRelConnectsElements") && (rel.RelatingElement === relatedElement))) {
      incompatibleConnections.push(rel);
    }
  }
  for (rel of relatedElement.ConnectedTo) {
    if (((rel.isA() === "IfcRelConnectsElements") && (rel.RelatedElement === relatingElement))) {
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
  for (rel of relatingElement.ConnectedTo) {
    if (((rel.isA() === "IfcRelConnectsElements") && (rel.RelatedElement === relatedElement))) {
      rel.Description = description;
      return rel;
    }
  }
  return file.create("IfcRelConnectsElements", { ...[ifcopenshell.guid.new()], OwnerHistory: api_owner_create_owner_history.createOwnerHistory(file), Description: description, RelatingElement: relatingElement, RelatedElement: relatedElement });
}
