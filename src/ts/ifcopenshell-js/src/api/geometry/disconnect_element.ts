// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/disconnect_element.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function disconnectElement(file: ifcopenshell.File, relatingElement: ifcopenshell.EntityInstance, relatedElement: ifcopenshell.EntityInstance): void {
  let rel: any;
  const incompatibleConnections = [];
  for (rel of relatingElement.ConnectedTo) {
    if (((rel.isA() === "IfcRelConnectsElements") && (rel.RelatedElement === relatedElement))) {
      incompatibleConnections.push(rel);
    }
  }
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
  for (rel of relatedElement.ConnectedFrom) {
    if (((rel.isA() === "IfcRelConnectsElements") && (rel.RelatingElement === relatingElement))) {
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
}
