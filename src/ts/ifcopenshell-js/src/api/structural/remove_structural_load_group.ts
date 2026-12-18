// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_load_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_structural_remove_structural_activity from "../../api/structural/remove_structural_activity.js";
import * as util_element from "../../util/element.js";
import * as util_structural from "../../util/structural.js";

export function removeStructuralLoadGroup(file: ifcopenshell.File, loadGroup: ifcopenshell.EntityInstance): void {
  let history: any;
  let factorGroups = [];
  if ((loadGroup.PredefinedType === "LOAD_COMBINATION")) {
    factorGroups = util_structural.getCombinationFactorGroups(loadGroup);
  }
  const activities = new Set<any>(Array.from<any>(loadGroup.IsGroupedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((o: any) => o.isA("IfcStructuralActivity")).map((o: any) => (o))));
  for (const activity of activities) {
    if (Array.from<any>((activity.HasAssignments ?? [])).map((rel: any) => ((rel.isA("IfcRelAssignsToGroup") && (rel.RelatingGroup !== loadGroup)))).some(Boolean)) {
      continue;
    }
    api_structural_remove_structural_activity.removeStructuralActivity(file, activity);
  }
  for (const inverse of file.getInverse(loadGroup)) {
    if ((inverse.isA("IfcRelAssignsToGroup") && ((inverse.RelatingGroup === loadGroup) || (inverse.RelatedObjects.length === 1)))) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  history = loadGroup.OwnerHistory;
  file.remove(loadGroup);
  if (history) {
    util_element.removeDeep2(file, history);
  }
  for (const group of factorGroups) {
    if (Array.from<any>((group.HasAssignments ?? [])).map((rel: any) => (rel.isA("IfcRelAssignsToGroup"))).some(Boolean)) {
      continue;
    }
    if (Array.from<any>(file.getInverse(group)).map((i: any) => (i.isA("IfcStructuralAnalysisModel"))).some(Boolean)) {
      continue;
    }
    removeStructuralLoadGroup(file, group);
  }
}
