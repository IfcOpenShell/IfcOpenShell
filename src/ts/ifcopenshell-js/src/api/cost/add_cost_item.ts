// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/add_cost_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignControl } from "../../api/control/assign_control.js";
import { assignObject } from "../../api/nest/assign_object.js";
import { createEntity } from "../../api/root/create_entity.js";

export function addCostItem(file: ifcopenshell.File, options: { costSchedule?: ifcopenshell.EntityInstance | null; costItem?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { costSchedule = null, costItem = null, } = options;
  const costItem_ = createEntity(file, { ifcClass: "IfcCostItem" });
  if (costSchedule) {
    assignControl(file, costSchedule, [costItem_]);
  } else if (costItem) {
    assignObject(file, [costItem_], costItem);
  }
  return costItem_;
}
