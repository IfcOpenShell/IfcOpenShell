// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_load_case.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_remove_pset from "../../api/pset/remove_pset.js";
import * as api_structural_remove_structural_activity from "../../api/structural/remove_structural_activity.js";
import * as api_structural_remove_structural_load_group from "../../api/structural/remove_structural_load_group.js";
import * as api_structural_unassign_structural_load_combination from "../../api/structural/unassign_structural_load_combination.js";
import * as util_element from "../../util/element.js";
import * as util_structural from "../../util/structural.js";

export function removeStructuralLoadCase(file: ifcopenshell.File, loadCase: ifcopenshell.EntityInstance): void {
  let history: any, rel: any;
  for (const combination of [...util_structural.getLoadCaseCombinations(loadCase).keys()]) {
    api_structural_unassign_structural_load_combination.unassignStructuralLoadCombination(file, loadCase, combination);
  }
  const loadGroups = Array.from<any>(loadCase.IsGroupedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((o: any) => (o.isA("IfcStructuralLoadGroup") && _isOnlyIn(o, new Set<any>([loadCase])))).map((o: any) => (o)));
  const removed = new Set<any>([loadCase, ...loadGroups]);
  const activities = new Set<any>(Array.from<any>(removed).flatMap((group: any) => Array.from<any>(group.IsGroupedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((o: any) => o.isA("IfcStructuralActivity")).map((o: any) => (o)))));
  for (const activity of activities) {
    if (_isOnlyIn(activity, removed)) {
      api_structural_remove_structural_activity.removeStructuralActivity(file, activity);
    }
  }
  for (const loadGroup of loadGroups) {
    api_structural_remove_structural_load_group.removeStructuralLoadGroup(file, loadGroup);
  }
  for (rel of Array.from<any>(loadCase.IsDefinedBy)) {
    if (rel.isA("IfcRelDefinesByProperties")) {
      api_pset_remove_pset.removePset(file, loadCase, rel.RelatingPropertyDefinition);
    }
  }
  for (rel of (loadCase.IsGroupedBy ?? [])) {
    history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  for (rel of loadCase.HasAssignments) {
    if ((rel.isA("IfcRelAssignsToGroup") && (rel.RelatedObjects.length === 1))) {
      history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  history = loadCase.OwnerHistory;
  file.remove(loadCase);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}

export function _isOnlyIn(product: ifcopenshell.EntityInstance, groups: Iterable<ifcopenshell.EntityInstance>): boolean {
  return Array.from<any>(Array.from<any>((product.HasAssignments ?? [])).filter((rel: any) => rel.isA("IfcRelAssignsToGroup")).map((rel: any) => (new Set<any>(groups).has(rel.RelatingGroup)))).every(Boolean);
}
