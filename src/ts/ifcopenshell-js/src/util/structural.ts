// Transpiled from src/ifcopenshell-python/ifcopenshell/util/structural.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as tupleKeys from "../helpers/collections.js";
import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import { getPlacement } from "../util/placement.js";

export function getAnalysisModels(item: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  if (item.isA("IfcStructuralLoadGroup")) {
    return Array.from<any>(item.LoadGroupFor);
  }
  return item.HasAssignments.filter((rel: any) => (rel.isA("IfcRelAssignsToGroup") && rel.RelatingGroup.isA("IfcStructuralAnalysisModel"))).map((rel: any) => (rel.RelatingGroup));
}

export function getModelItems(model: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const items = new Map<any, any>();
  for (const rel of model.IsGroupedBy) {
    new Map<any, any>([...Array.from<any>(rel.RelatedObjects).filter((o: any) => o.isA("IfcStructuralItem"))].map((k: any) => [k, null] as const)).forEach((v: any, k: any) => items.set(k, v));
  }
  return Array.from<any>([...items.keys()]);
}

export function getModelLoadGroups(model: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return Array.from<any>((model.LoadedBy ?? []));
}

export function getModelLoadCases(model: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let candidates: any;
  const cases = new Map<any, any>();
  for (const group of getModelLoadGroups(model)) {
    if ((group.PredefinedType === "LOAD_COMBINATION")) {
      candidates = Array.from<any>([...getCombinationFactors(group).keys()]);
    } else {
      candidates = [group];
    }
    new Map<any, any>([...Array.from<any>(candidates).filter((c: any) => (c.PredefinedType === "LOAD_CASE"))].map((k: any) => [k, null] as const)).forEach((v: any, k: any) => cases.set(k, v));
  }
  return Array.from<any>([...cases.keys()]);
}

export const FACTOR_GROUP_TYPES: any = ["LOAD_COMBINATION_GROUP", "LOAD_GROUP"];

export function isFactorGroup(group: ifcopenshell.EntityInstance): boolean {
  return (group.isA("IfcStructuralLoadGroup") && !(group.isA("IfcStructuralLoadCase")) && FACTOR_GROUP_TYPES.includes(group.PredefinedType));
}

export function getCombinationFactorGroups(combination: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let group: any, within: any;
  within = new Map<any, any>();
  const pending = [combination];
  while (pending.length > 0) {
    group = pending.shift();
    for (const rel of group.IsGroupedBy) {
      for (const related of rel.RelatedObjects) {
        if (isFactorGroup(related)) {
          if (!within.has(related)) {
            within.set(related, []);
            pending.push(related);
          }
          if ((group !== combination)) {
            within.get(related).push(group);
          }
        }
      }
    }
  }
  const groups = [];
  while ((within?.size ?? 0) > 0) {
    const ready = [...within.entries()].filter(([g, parents]: any) => !(Array.from<any>(parents).map((p: any) => (within.has(p))).some(Boolean))).map(([g, parents]: any) => (g));
    for (group of ((ready.length > 0) ? ready : Array.from<any>([...within.keys()]))) {
      groups.push(group);
      within.delete(group);
    }
  }
  return groups;
}

export function getCombinationFactors(combination: ifcopenshell.EntityInstance, options: { includeCoefficient?: boolean; } = {}): Map<ifcopenshell.EntityInstance, number> {
  let { includeCoefficient = true, } = options;
  let factors: any, group: any, path: any, scale: any;
  factors = new Map<any, any>();
  const pending = [[combination, 1.0, tupleKeys.frozenset([combination])]];
  while (pending.length > 0) {
    [group, scale, path] = pending.pop();
    if (((group.Coefficient != null) && (includeCoefficient || (group !== combination)))) {
      scale *= group.Coefficient;
    }
    for (const rel of group.IsGroupedBy) {
      const factor = (scale * (rel.isA("IfcRelAssignsToGroupByFactor") ? rel.Factor : 1.0));
      for (const related of rel.RelatedObjects) {
        if (!(related.isA("IfcStructuralLoadGroup"))) {
          continue;
        }
        if (isFactorGroup(related)) {
          if (!path.has(related)) {
            pending.push([related, factor, new Set<any>([...path, ...new Set<any>([related])])]);
          }
        } else {
          factors.set(related, ((factors.has(related) ? factors.get(related) : 0.0) + factor));
        }
      }
    }
  }
  return factors;
}

export function getLoadCaseCombinations(loadCase: ifcopenshell.EntityInstance): Map<ifcopenshell.EntityInstance, number> {
  const combinations = [];
  const seen = new Set<any>();
  const pending = [loadCase];
  while (pending.length > 0) {
    const group = pending.pop();
    for (const rel of (group.HasAssignments ?? [])) {
      if ((!(rel.isA("IfcRelAssignsToGroup")) || seen.has(rel.RelatingGroup))) {
        continue;
      }
      const parent = rel.RelatingGroup;
      seen.add(parent);
      if ((parent.isA("IfcStructuralLoadGroup") && (parent.PredefinedType === "LOAD_COMBINATION"))) {
        combinations.push(parent);
      } else if (isFactorGroup(parent)) {
        pending.push(parent);
      }
    }
  }
  const result = new Map<any, any>();
  for (const combination of combinations) {
    const factors = getCombinationFactors(combination);
    if (factors.has(loadCase)) {
      result.set(combination, factors.get(loadCase));
    }
  }
  return result;
}

export function getGroupActivities(loadGroup: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let candidates: any;
  const activities = new Map<any, any>();
  for (const rel of loadGroup.IsGroupedBy) {
    if (rel.isA("IfcRelAssignsToGroupByFactor")) {
      continue;
    }
    for (const related of rel.RelatedObjects) {
      if (related.isA("IfcStructuralActivity")) {
        candidates = [related];
      } else if ((related.isA("IfcStructuralLoadGroup") && (related.PredefinedType === "LOAD_GROUP"))) {
        candidates = getGroupActivities(related);
      } else {
        continue;
      }
      new Map<any, any>([...candidates].map((k: any) => [k, null] as const)).forEach((v: any, k: any) => activities.set(k, v));
    }
  }
  return Array.from<any>([...activities.keys()]);
}

export function getItemActivities(item: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return item.AssignedStructuralActivity.map((rel: any) => (rel.RelatedStructuralActivity));
}

export function getActivityItem(activity: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  for (const rel of activity.AssignedToStructuralItem) {
    return rel.RelatingElement;
  }
  return null;
}

export function getActivityLoadCases(activity: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let cases: any, groups: any, seen: any;
  cases = new Map<any, any>();
  [groups, seen] = [_loadGroupsOf(activity), new Set<any>()];
  while (groups.length > 0) {
    const group = groups.shift();
    if (seen.has(group)) {
      continue;
    }
    seen.add(group);
    if ((group.PredefinedType === "LOAD_CASE")) {
      cases.set(group, null);
    } else if ((group.PredefinedType === "LOAD_GROUP")) {
      groups.push(...(_loadGroupsOf(group) as any));
    }
  }
  return Array.from<any>([...cases.keys()]);
}

export function getGlobalAxes(activity: ifcopenshell.EntityInstance): np.NDArray {
  let p: any;
  const item = getActivityItem(activity);
  let models = (item ? getAnalysisModels(item) : []);
  models.push(...Array.from<any>(getActivityLoadCases(activity)).flatMap((case_: any) => Array.from<any>(getAnalysisModels(case_)).map((m: any) => (m))));
  const placements = models.flatMap((m: any) => ((p = ("SharedPlacement" in Object(m) ? m["SharedPlacement"] : null))) ? [p] : []);
  placements.push(activity.ObjectPlacement);
  for (const placement of placements) {
    if (placement) {
      return getPlacement({ placement }).copy().slice(":3", ":3");
    }
  }
  return (np.eye(3) as np.NDArray);
}

export function isProjected(activity: ifcopenshell.EntityInstance): boolean {
  return ((("ProjectedOrTrue" in Object(activity) ? activity["ProjectedOrTrue"] : null) === "PROJECTED_LENGTH") && (activity.GlobalOrLocal !== "LOCAL_COORDS"));
}

export function getTrueLengthFactor(activity: ifcopenshell.EntityInstance, force: any, memberAxis: np.NDArray | Array<number>): number {
  let axisSize: any, size: any;
  if (!(isProjected(activity))) {
    return 1.0;
  }
  force = np.matmul(getGlobalAxes(activity), (np.array(force, "float64") as np.NDArray));
  const axis = (np.array(memberAxis, "float64") as np.NDArray);
  [size, axisSize] = [Number((np.linalg.norm(np.asarray(force)) as number)), Number((np.linalg.norm(axis) as number))];
  if (((size < 1e-12) || (axisSize < 1e-12))) {
    return 1.0;
  }
  const cosine = Number((np.dot(ndarray.asarray(np.divide(np.asarray(force), size)), np.divide(axis, axisSize)) as number));
  if ((activity.isA("IfcStructuralPlanarAction") || activity.isA("IfcStructuralSurfaceAction"))) {
    return Math.min(Math.abs(cosine), 1.0);
  }
  return Number(Math.sqrt(Math.max(0.0, (1.0 - (cosine * cosine)))));
}

export function getMemberConnections(member: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return member.ConnectedBy.map((rel: any) => (rel.RelatedStructuralConnection));
}

export function getConnectionMembers(connection: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return connection.ConnectsStructuralMembers.map((rel: any) => (rel.RelatingStructuralMember));
}

export function getBoundaryConditionClass(connection: ifcopenshell.EntityInstance): string {
  if (connection.isA("IfcStructuralPointConnection")) {
    return "IfcBoundaryNodeCondition";
  } else if (connection.isA("IfcStructuralCurveConnection")) {
    return "IfcBoundaryEdgeCondition";
  } else if (connection.isA("IfcStructuralSurfaceConnection")) {
    return "IfcBoundaryFaceCondition";
  }
  throw new Error(`${connection} is not a point, curve or surface connection`);
}

export function getStructuralMembers(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return _linked(element, "IfcStructuralMember");
}

export function getBuildingElements(member: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return _linked(member, "IfcElement");
}

export function _linked(product: ifcopenshell.EntityInstance, ifcClass: string): Array<ifcopenshell.EntityInstance> {
  let rel: any;
  const candidates = [];
  for (rel of product.HasAssignments) {
    if (rel.isA("IfcRelAssignsToProduct")) {
      candidates.push(rel.RelatingProduct);
    }
  }
  for (rel of ("ReferencedBy" in Object(product) ? product["ReferencedBy"] : [])) {
    if (rel.isA("IfcRelAssignsToProduct")) {
      candidates.push(...(rel.RelatedObjects as any));
    }
  }
  for (rel of ("HasStructuralMember" in Object(product) ? product["HasStructuralMember"] : [])) {
    candidates.push(rel.RelatedStructuralMember);
  }
  for (rel of ("ReferencesElement" in Object(product) ? product["ReferencesElement"] : [])) {
    candidates.push(rel.RelatingElement);
  }
  return Array.from<any>([...new Map<any, any>([...Array.from<any>(candidates).filter((c: any) => c.isA(ifcClass))].map((k: any) => [k, null] as const)).keys()]);
}

export function _loadGroupsOf(product: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return product.HasAssignments.filter((rel: any) => (rel.isA("IfcRelAssignsToGroup") && rel.RelatingGroup.isA("IfcStructuralLoadGroup"))).map((rel: any) => (rel.RelatingGroup));
}
