// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/calculate_resource_work.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addResourceTime } from "../../api/resource/add_resource_time.js";
import { isAttributeLocked } from "../../util/constraint.js";
import { getResourceRequiredWork } from "../../util/resource.js";

export function calculateResourceWork(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance): void {
  if (isAttributeLocked(resource, "Usage.ScheduleWork")) {
    return null;
  }
  const amountWorked = getResourceRequiredWork(resource);
  if (!(amountWorked)) {
    return null;
  }
  if (!(resource.Usage)) {
    addResourceTime(file, resource);
  }
  resource.Usage.ScheduleWork = amountWorked;
}
