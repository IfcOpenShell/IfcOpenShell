// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/unassign_structural_load_combination.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as api_structural_remove_structural_load_group from "../../api/structural/remove_structural_load_group.js";
import * as util_element from "../../util/element.js";
import * as util_structural from "../../util/structural.js";

export function unassignStructuralLoadCombination(file: ifcopenshell.File, loadCase: ifcopenshell.EntityInstance, loadCombination: ifcopenshell.EntityInstance): void {
  let group: any, rel: any;
  const factorGroups = util_structural.getCombinationFactorGroups(loadCombination);
  for (group of [...[loadCombination], ...factorGroups]) {
    for (rel of Array.from<any>(group.IsGroupedBy)) {
      if (rel.RelatedObjects.includes(loadCase)) {
        _removeFromGroup(file, rel, loadCase);
      }
    }
  }
  const within = new Set<any>(Array.from<any>([...[loadCombination], ...factorGroups]).map((g: any) => (g.id())));
  for (group of Array.from<any>(factorGroups).reverse()) {
    if (Array.from<any>(group.IsGroupedBy).map((rel: any) => (rel.RelatedObjects)).some(Boolean)) {
      continue;
    }
    for (rel of Array.from<any>((group.HasAssignments ?? []))) {
      if ((rel.isA("IfcRelAssignsToGroup") && within.has(rel.RelatingGroup.id()))) {
        _removeFromGroup(file, rel, group);
      }
    }
    if (!(_isUsed(file, group))) {
      api_structural_remove_structural_load_group.removeStructuralLoadGroup(file, group);
    }
  }
}

export function _removeFromGroup(file: ifcopenshell.File, rel: ifcopenshell.EntityInstance, related: ifcopenshell.EntityInstance): void {
  if ((rel.RelatedObjects.length === 1)) {
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  } else {
    rel.RelatedObjects = rel.RelatedObjects.filter((o: any) => (o !== related));
    api_owner_update_owner_history.updateOwnerHistory(file, rel);
  }
}

export function _isUsed(file: ifcopenshell.File, group: ifcopenshell.EntityInstance): boolean {
  return (Array.from<any>((group.HasAssignments ?? [])).map((rel: any) => (rel.isA("IfcRelAssignsToGroup"))).some(Boolean) || Array.from<any>(file.getInverse(group)).map((i: any) => (i.isA("IfcStructuralAnalysisModel"))).some(Boolean));
}
