// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/calculate_cost_item_resource_value.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addCostValue } from "../../api/cost/add_cost_value.js";
import { editCostValueFormula } from "../../api/cost/edit_cost_value_formula.js";
import { removeCostValue } from "../../api/cost/remove_cost_value.js";
import { getCost, getParentCost, getQuantity } from "../../util/resource.js";

export function calculateCostItemResourceValue(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance): void {
  let cost: any, costValue: any, unit: any;
  for (costValue of (costItem.CostValues ?? [])) {
    removeCostValue(file, costItem, costValue);
  }
  const resources = [];
  for (const rel of (costItem.Controls ?? [])) {
    for (const relatedObject of rel.RelatedObjects) {
      if (relatedObject.isA("IfcConstructionResource")) {
        resources.push(relatedObject);
      } else if (relatedObject.isA("IfcTask")) {
        for (const rel2 of (relatedObject.OperatesOn ?? [])) {
          for (const relatedObject2 of rel2.RelatedObjects) {
            if (relatedObject2.isA("IfcConstructionResource")) {
              resources.push(relatedObject2);
            }
          }
        }
      }
    }
  }
  for (const resource of resources) {
    [cost, unit] = getCost(resource);
    if ((cost == null)) {
      const parentCost = getParentCost(resource);
      if (parentCost?.length > 0) {
        [cost, unit] = parentCost;
      }
    }
    let quantity = getQuantity(resource);
    if ((cost == null)) {
      continue;
    }
    if ((unit && unit.includes("day"))) {
      quantity = (quantity / 8);
    }
    const formula = `${cost}*${quantity}`;
    costValue = addCostValue(file, costItem);
    costValue.Name = resource.Name;
    editCostValueFormula(file, costValue, formula);
  }
}
