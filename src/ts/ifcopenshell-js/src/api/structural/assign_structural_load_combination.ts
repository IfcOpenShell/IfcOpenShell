// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/assign_structural_load_combination.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignGroup } from "../../api/group/assign_group.js";
import { createOwnerHistory } from "../../api/owner/create_owner_history.js";
import { updateOwnerHistory } from "../../api/owner/update_owner_history.js";
import { createEntity } from "../../api/root/create_entity.js";
import { unassignStructuralLoadCombination } from "../../api/structural/unassign_structural_load_combination.js";
import { getCombinationFactorGroups } from "../../util/structural.js";

export function assignStructuralLoadCombination(file: ifcopenshell.File, loadCase: ifcopenshell.EntityInstance, loadCombination: ifcopenshell.EntityInstance, options: { factor?: number; } = {}): ifcopenshell.EntityInstance {
  let { factor = 1.0, } = options;
  let rel: any;
  if ((!(loadCase.isA("IfcStructuralLoadCase")) && !((loadCase.isA("IfcStructuralLoadGroup") && (loadCase.PredefinedType === "LOAD_CASE"))))) {
    throw new Error(`Only load cases can be combined, not ${loadCase}`);
  }
  if ((loadCombination.PredefinedType !== "LOAD_COMBINATION")) {
    throw new Error(`${loadCombination} is not a load combination`);
  }
  if ((file.schema() === "IFC2X3")) {
    return _assignByGroup(file, loadCase, loadCombination, factor);
  }
  if (((rel = _theOnlyPlace(loadCase, loadCombination)) && ((rel.RelatingGroup === loadCombination) && rel.isA("IfcRelAssignsToGroupByFactor") && (rel.Factor === factor)))) {
    return rel;
  }
  unassignStructuralLoadCombination(file, loadCase, loadCombination);
  for (rel of loadCombination.IsGroupedBy) {
    if ((rel.isA("IfcRelAssignsToGroupByFactor") && (rel.Factor === factor))) {
      rel.RelatedObjects = [...rel.RelatedObjects, ...[loadCase]];
      updateOwnerHistory(file, rel);
      return rel;
    }
  }
  return file.create("IfcRelAssignsToGroupByFactor", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: createOwnerHistory(file), RelatedObjects: [loadCase], RelatingGroup: loadCombination, Factor: factor });
}

export function _theOnlyPlace(loadCase: ifcopenshell.EntityInstance, loadCombination: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  const groups = [...[loadCombination], ...getCombinationFactorGroups(loadCombination)];
  const places = Array.from<any>(groups).flatMap((group: any) => Array.from<any>(group.IsGroupedBy).filter((rel: any) => rel.RelatedObjects.includes(loadCase)).map((rel: any) => (rel)));
  return ((places.length === 1) ? places[0] : null);
}

export function _isOwnFactorGroup(group: ifcopenshell.EntityInstance, loadCombination: ifcopenshell.EntityInstance, factor: number): boolean {
  return (group.isA("IfcStructuralLoadGroup") && (group.PredefinedType === "LOAD_COMBINATION_GROUP") && (group.Coefficient === factor) && Array.from<any>(Array.from<any>((group.HasAssignments ?? [])).filter((rel: any) => rel.isA("IfcRelAssignsToGroup")).map((rel: any) => ((rel.RelatingGroup === loadCombination)))).every(Boolean) && Array.from<any>(Array.from<any>(group.IsGroupedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).map((o: any) => ((o.isA("IfcStructuralLoadGroup") && (o.PredefinedType === "LOAD_CASE")))))).every(Boolean));
}

export function _assignByGroup(file: ifcopenshell.File, loadCase: ifcopenshell.EntityInstance, loadCombination: ifcopenshell.EntityInstance, factor: number): ifcopenshell.EntityInstance {
  let group: any, rel: any;
  if (((rel = _theOnlyPlace(loadCase, loadCombination)) && _isOwnFactorGroup(rel.RelatingGroup, loadCombination, factor))) {
    if (Array.from<any>(loadCombination.IsGroupedBy).flatMap((r: any) => Array.from<any>(r.RelatedObjects).map((o: any) => (o))).includes(rel.RelatingGroup)) {
      return rel;
    }
  }
  unassignStructuralLoadCombination(file, loadCase, loadCombination);
  for (group of Array.from<any>(loadCombination.IsGroupedBy).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).map((o: any) => (o)))) {
    if (_isOwnFactorGroup(group, loadCombination, factor)) {
      return assignGroup(file, [loadCase], group);
    }
  }
  group = createEntity(file, { ifcClass: "IfcStructuralLoadGroup", predefinedType: "LOAD_COMBINATION_GROUP", name: `${(loadCombination.Name || "Combination")} x ${((v: number) => { const t = Number(v.toPrecision(6)); const e = t === 0 ? 0 : Math.floor(Math.log10(Math.abs(t))); return e < -4 || e >= 6 ? t.toExponential().replace(/e([+-])(\d)$/, "e$10$2") : String(t); })(factor)}` });
  group.ActionType = "NOTDEFINED";
  group.ActionSource = "NOTDEFINED";
  group.Coefficient = factor;
  assignGroup(file, [group], loadCombination);
  return assignGroup(file, [loadCase], group);
}
