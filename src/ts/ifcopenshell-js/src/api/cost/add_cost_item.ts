// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/add_cost_item.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_control_assign_control from "../../api/control/assign_control.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addCostItem(file: ifcopenshell.File, options: { costSchedule?: ifcopenshell.EntityInstance | null; costItem?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { costSchedule = null, costItem = null, } = options;
  const costItem_ = api_root_create_entity.createEntity(file, { ifcClass: "IfcCostItem" });
  if (costSchedule) {
    api_control_assign_control.assignControl(file, costSchedule, [costItem_]);
  } else if (costItem) {
    api_nest_assign_object.assignObject(file, [costItem_], costItem);
  }
  return costItem_;
}
