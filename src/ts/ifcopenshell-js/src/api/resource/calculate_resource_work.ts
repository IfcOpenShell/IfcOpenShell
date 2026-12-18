// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/calculate_resource_work.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_resource_add_resource_time from "../../api/resource/add_resource_time.js";
import * as util_constraint from "../../util/constraint.js";
import * as util_resource from "../../util/resource.js";

export function calculateResourceWork(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance): void {
  if (util_constraint.isAttributeLocked(resource, "Usage.ScheduleWork")) {
    return null;
  }
  const amountWorked = util_resource.getResourceRequiredWork(resource);
  if (!(amountWorked)) {
    return null;
  }
  if (!(resource.Usage)) {
    api_resource_add_resource_time.addResourceTime(file, resource);
  }
  resource.Usage.ScheduleWork = amountWorked;
}
