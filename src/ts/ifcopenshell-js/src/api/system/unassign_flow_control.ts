// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/unassign_flow_control.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignFlowControl(file: ifcopenshell.File, relatingFlowElement: ifcopenshell.EntityInstance, relatedFlowControl: ifcopenshell.EntityInstance): void {
  if (!(relatedFlowControl.AssignedToFlowElement.length > 0)) {
    return null;
  }
  const assignment = relatedFlowControl.AssignedToFlowElement[0];
  if ((assignment.RelatingFlowElement !== relatingFlowElement)) {
    return null;
  }
  if ((assignment.RelatedControlElements.length === 1)) {
    const history = assignment.OwnerHistory;
    file.remove(assignment);
    if (history) {
      util_element.removeDeep2(file, history);
    }
    return null;
  }
  const relatedFlowControls = Array.from<any>(assignment.RelatedControlElements);
  ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedFlowControls, relatedFlowControls.indexOf(relatedFlowControl));
  assignment.RelatedControlElements = relatedFlowControls;
  api_owner_update_owner_history.updateOwnerHistory(file, assignment);
}
