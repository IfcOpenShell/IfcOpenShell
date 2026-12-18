// Transpiled from src/ifcopenshell-python/ifcopenshell/util/resource.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as util_cost from "../util/cost.js";
import * as util_date from "../util/date.js";
import * as util_element from "../util/element.js";

export type PRODUCTIVITY_PSET_DATA = { [key: string]: any } | null;

export const RESOURCES_TO_QUANTITIES: { [key: string]: Array<string> } = ({ "IfcCrewResource": ["IfcQuantityTime"], "IfcLaborResource": ["IfcQuantityTime"], "IfcSubContractResource": ["IfcQuantityTime"], "IfcConstructionEquipmentResource": ["IfcQuantityTime"], "IfcConstructionMaterialResource": ["IfcQuantityVolume", "IfcQuantityArea", "IfcQuantityLength", "IfcQuantityWeight"], "IfcConstructionProductResource": ["IfcQuantityCount"] });

export function getProductivity(resource: ifcopenshell.EntityInstance, options: { shouldInherit?: boolean; } = {}): PRODUCTIVITY_PSET_DATA {
  let { shouldInherit = true, } = options;
  let productivity = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(util_element.getPsets(resource), "EPset_Productivity");
  if ((shouldInherit && !(Object.keys(productivity ?? {}).length > 0))) {
    productivity = getParentProductivity(resource);
  }
  return productivity;
}

export function getParentProductivity(resource: ifcopenshell.EntityInstance): PRODUCTIVITY_PSET_DATA {
  if (!(resource.Nests.length > 0)) {
    return null;
  } else {
    const parentResource = resource.Nests[0].RelatingObject;
    const productivity = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(util_element.getPsets(parentResource), "EPset_Productivity");
    return productivity;
  }
  return null;
}

export function getUnitConsumed(productivity: PRODUCTIVITY_PSET_DATA): any | null {
  let duration: any;
  duration = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(productivity, "BaseQuantityConsumed");
  if (!(duration)) {
    return null;
  }
  return util_date.ifc2datetime(duration);
}

export function getQuantityProduced(productivity: PRODUCTIVITY_PSET_DATA): number {
  if (!(Object.keys(productivity ?? {}).length > 0)) {
    return 0.0;
  }
  return ((d: any, k: any) => (k in Object(d) ? d[k] : 0.0))(productivity, "BaseQuantityProducedValue");
}

export function getQuantityProducedName(productivity: PRODUCTIVITY_PSET_DATA): any {
  if (!(Object.keys(productivity ?? {}).length > 0)) {
    return "";
  }
  return ((d: any, k: any) => (k in Object(d) ? d[k] : ""))(productivity, "BaseQuantityProducedName");
}

export function getTotalQuantityProduced(resource: ifcopenshell.EntityInstance, quantityNameInProcess: string): number {
  let name: any, product: any, pset: any, psets: any, value: any;
  function getProductQuantity(product: ifcopenshell.EntityInstance, quantityName: string): any {
    const psets = util_element.getPsets(product);
    for (const pset of Object.values<any>(psets)) {
      for (const [name, value] of Object.entries<any>(pset)) {
        if ((name === quantityName)) {
          return Number(value);
        }
      }
    }
    return null;
  }

  let total = 0.0;
  const products = getParametricResourceProducts(resource);
  if ((quantityNameInProcess === "Count")) {
    total = products.length;
  } else {
    for (product of products) {
      total += (getProductQuantity(product, quantityNameInProcess) || 0);
    }
  }
  return total;
}

export function getParametricResourceProducts(resource: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const products = [];
  for (const rel of (resource.HasAssignments ?? [])) {
    if (!(rel.isA("IfcRelAssignsToProcess"))) {
      continue;
    }
    for (const rel2 of (rel.RelatingProcess.HasAssignments ?? [])) {
      if (!(rel2.isA("IfcRelAssignsToProduct"))) {
        continue;
      }
      products.push(rel2.RelatingProduct);
    }
  }
  return products;
}

export function getTaskAssignments(resource: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  for (const rel of (resource.HasAssignments ?? [])) {
    if (!(rel.isA("IfcRelAssignsToProcess"))) {
      continue;
    }
    return rel.RelatingProcess;
  }
  return null;
}

export function getResourceRequiredWork(resource: ifcopenshell.EntityInstance): string | null {
  let baseQuantityConsumed: any, productivityRatio: any, requiredWork: any, timeConsumed: any;
  const productivity = getProductivity(resource);
  if (Object.keys(productivity ?? {}).length > 0) {
    const quantityProduced = getQuantityProduced(productivity);
    const unitConsumed = getUnitConsumed(productivity);
    timeConsumed = ("tdelta" in Object(unitConsumed) ? unitConsumed["tdelta"] : unitConsumed);
    const quantityNameInProcess = getQuantityProducedName(productivity);
    const totalQuantityToProduce = getTotalQuantityProduced(resource, quantityNameInProcess);
    if ((!(timeConsumed) || !(quantityProduced) || !(totalQuantityToProduce))) {
      return null;
    }
    let isoString = "";
    baseQuantityConsumed = (((d: any, k: any) => (k in Object(d) ? d[k] : ""))(productivity, "BaseQuantityConsumed") || "");
    if (baseQuantityConsumed.includes("T")) {
      const seconds = ((((Math.floor(timeConsumed / 86400000000) * 24) * 60) * 60) + Math.floor((((timeConsumed) % 86400000000) + 86400000000) % 86400000000 / 1000000));
      productivityRatio = (seconds / quantityProduced);
      requiredWork = (totalQuantityToProduce * productivityRatio);
      isoString = `PT${((requiredWork / 60) / 60)}H`;
    } else {
      const days = (Math.floor(timeConsumed / 86400000000) + (Math.floor((((timeConsumed) % 86400000000) + 86400000000) % 86400000000 / 1000000) / ((24 * 60) * 60)));
      productivityRatio = (days / quantityProduced);
      requiredWork = (totalQuantityToProduce * productivityRatio);
      isoString = `P${requiredWork}D`;
    }
    return isoString;
  }
  return null;
}

export function getNestedResources(resource: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return Array.from<any>((resource.IsNestedBy ?? [])).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).map((object: any) => (object)));
}

export function getCost(resource: ifcopenshell.EntityInstance): [number | null, string | null] {
  let baseCosts: any, cost: any, unit: any, unitBasis: any, unitComponent: any;
  [cost, unit] = [null, null];
  if ((baseCosts = resource.BaseCosts)?.length > 0) {
    const costs = baseCosts.map((costValue: any) => (util_cost.calculateAppliedValue(resource, costValue)));
    cost = Array.from<any>(costs).reduce((a: any, b: any) => a + b, 0);
    unitBasis = (Array.from<any>(baseCosts).filter((costValue: any) => (unitBasis = costValue.UnitBasis)).map((costValue: any) => (unitBasis))[0] ?? null);
    if ((unitBasis && (unitComponent = unitBasis.UnitComponent).isA("IfcConversionBasedUnit"))) {
      unit = unitComponent.Name;
    }
  }
  return [cost, unit];
}

export function getQuantity(resource: ifcopenshell.EntityInstance): number {
  if ((resource.Usage && resource.Usage.ScheduleWork)) {
    const duration = util_date.ifc2datetime(resource.Usage.ScheduleWork);
    return ((duration / 1e6) / 3600);
  }
  const quantity = resource.BaseQuantity;
  return ((quantity == null) ? 1.0 : (quantity.get(3) as any));
}

export function getParentCost(resource: ifcopenshell.EntityInstance): [number | null, string | null] | null {
  let nests: any;
  if (!((nests = resource.Nests).length > 0)) {
    return null;
  } else {
    const cost = getCost(nests[0].RelatingObject);
    return cost;
  }
  return null;
}
