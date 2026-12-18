// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/assign_flow_control.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignFlowControl(file: ifcopenshell.File, relatingFlowElement: ifcopenshell.EntityInstance, relatedFlowControl: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let assignment: any;
  if (relatedFlowControl.AssignedToFlowElement.length > 0) {
    assignment = relatedFlowControl.AssignedToFlowElement[0];
    if ((assignment.RelatingFlowElement === relatingFlowElement)) {
      return assignment;
    }
    return null;
  }
  if (relatingFlowElement.HasControlElements.length > 0) {
    assignment = relatingFlowElement.HasControlElements[0];
    if (assignment.RelatedControlElements.includes(relatedFlowControl)) {
      return assignment;
    }
    const relatedFlowControls = new Set<any>(assignment.RelatedControlElements);
    relatedFlowControls.add(relatedFlowControl);
    assignment.RelatedControlElements = Array.from<any>(relatedFlowControls);
    api_owner_update_owner_history.updateOwnerHistory(file, assignment);
    return assignment;
  }
  assignment = file.create("IfcRelFlowControlElements", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedControlElements": [relatedFlowControl], "RelatingFlowElement": relatingFlowElement }) });
  return assignment;
}
