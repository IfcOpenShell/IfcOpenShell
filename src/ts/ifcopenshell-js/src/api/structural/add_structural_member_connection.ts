// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_member_connection.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addStructuralMemberConnection(file: ifcopenshell.File, relatingStructuralMember: ifcopenshell.EntityInstance, relatedStructuralConnection: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const connection of (relatedStructuralConnection.ConnectsStructuralMembers ?? [])) {
    if ((connection.RelatingStructuralMember === relatingStructuralMember)) {
      return connection;
    }
  }
  const rel = api_root_create_entity.createEntity(file, { ifcClass: "IfcRelConnectsStructuralMember" });
  rel.RelatingStructuralMember = relatingStructuralMember;
  rel.RelatedStructuralConnection = relatedStructuralConnection;
  return rel;
}
