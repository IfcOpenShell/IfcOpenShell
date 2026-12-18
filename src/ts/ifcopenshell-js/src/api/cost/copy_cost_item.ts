// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/copy_cost_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject } from "../../api/nest/assign_object.js";
import { unassignObject } from "../../api/nest/unassign_object.js";
import { copy, copyDeep } from "../../util/element.js";

export function copyCostItem(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(costItem);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  new_cost_items!: Array<ifcopenshell.EntityInstance>;
  execute(costItem: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> {
    this.new_cost_items = [];
    this.duplicateCostItem(costItem);
    return ((this.new_cost_items.length === 1) ? this.new_cost_items[0] : this.new_cost_items);
  }

  duplicateCostItem(costItem: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    const newCostItem = copyDeep(this.file, costItem);
    this.new_cost_items.push(newCostItem);
    this.copyIndirectAttributes(costItem, newCostItem);
    return newCostItem;
  }

  copyIndirectAttributes(fromElement: ifcopenshell.EntityInstance, toElement: ifcopenshell.EntityInstance): void {
    for (let inverse of this.file.getInverse(fromElement)) {
      if (inverse.isA("IfcRelDefinesByProperties")) {
        inverse = copy(this.file, inverse);
        inverse.RelatedObjects = [toElement];
        const pset = copyDeep(this.file, inverse.RelatingPropertyDefinition);
        inverse.RelatingPropertyDefinition = pset;
      } else if ((inverse.isA("IfcRelNests") && (inverse.RelatingObject === fromElement))) {
        const nestedCostItems = inverse.RelatedObjects;
        if (nestedCostItems.length > 0) {
          const newCostItems = [];
          for (const costItem of nestedCostItems) {
            const newCostItem = this.duplicateCostItem(costItem);
            newCostItems.push(newCostItem);
          }
          inverse = copy(this.file, inverse);
          inverse.RelatingObject = toElement;
          inverse.RelatedObjects = newCostItems;
          unassignObject(this.file, newCostItems);
          assignObject(this.file, newCostItems, toElement);
        }
      } else {
        for (const [i, value] of Array.from<any>(inverse.entries().map(([, v]) => v)).entries()) {
          if ((value === fromElement)) {
            const newInverse = copy(this.file, inverse);
            newInverse.set(i, toElement);
          } else if (((Array.isArray(value) || Array.isArray(value)) && value.includes(fromElement))) {
            const newValue = Array.from<any>(value);
            newValue.push(toElement);
            inverse.set(i, newValue);
          }
        }
      }
    }
  }

}
