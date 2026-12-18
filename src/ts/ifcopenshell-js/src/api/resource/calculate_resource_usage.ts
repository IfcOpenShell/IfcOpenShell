// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/calculate_resource_usage.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_constraint from "../../util/constraint.js";
import * as util_date from "../../util/date.js";
import * as util_resource from "../../util/resource.js";

export function calculateResourceUsage(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance): void {
  let hoursPerDay: any, personHours: any, taskDuration: any;
  if (util_constraint.isAttributeLocked(resource, "Usage.ScheduleUsage")) {
    return null;
  }
  if ((!(resource.Usage) || !(resource.Usage.ScheduleWork))) {
    return null;
  }
  const task = util_resource.getTaskAssignments(resource);
  if ((!(task) || !(task.TaskTime))) {
    return null;
  }
  if ((!(task.TaskTime.DurationType) || (task.TaskTime.DurationType === "WORKTIME"))) {
    hoursPerDay = 8;
  } else {
    hoursPerDay = 24;
  }
  taskDuration = util_date.ifc2datetime(task.TaskTime.ScheduleDuration);
  let seconds = (((Math.floor(taskDuration / 86400000000) * hoursPerDay) * 60) * 60);
  seconds += Math.floor((((taskDuration) % 86400000000) + 86400000000) % 86400000000 / 1000000);
  personHours = util_date.ifc2datetime(resource.Usage.ScheduleWork);
  const requiredResources = ((personHours / 1e6) / seconds);
  resource.Usage.ScheduleUsage = Number(requiredResources);
}
