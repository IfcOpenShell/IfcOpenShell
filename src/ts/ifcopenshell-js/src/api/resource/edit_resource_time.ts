// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/edit_resource_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_calculate_task_duration from "../../api/sequence/calculate_task_duration.js";
import * as temporal from "../../helpers/temporal.js";
import * as util_constraint from "../../util/constraint.js";
import * as util_date from "../../util/date.js";
import * as util_resource from "../../util/resource.js";

export function editResourceTime(file: ifcopenshell.File, resourceTime: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(resourceTime, attributes); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(resourceTime: ifcopenshell.EntityInstance, attributes: { [key: string]: string | number | temporal.Temporal.PlainDateTime | number | null }): void {
    const resource = this.getResource(resourceTime);
    if (((((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ScheduleWork") != null) && Object.keys(attributes).includes("ScheduleFinish"))) {
      delete attributes["ScheduleFinish"];
    }
    if (((((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ActualWork") != null) && Object.keys(attributes).includes("ActualFinish"))) {
      delete attributes["ActualFinish"];
    }
    for (let [name, value] of Object.entries<any>(attributes)) {
      const metrics = util_constraint.getMetricConstraints(resource, ("Usage." + name));
      if ((metrics?.length > 0 && util_constraint.isHardConstraint(metrics[0]))) {
        continue;
      }
      if (value) {
        if ((name.includes("Start") || name.includes("Finish") || (name === "StatusTime"))) {
          value = util_date.datetime2ifc(value, "IfcDateTime");
        } else if (((name === "ScheduleWork") || (name === "ActualWork") || (name === "RemainingTime"))) {
          value = util_date.datetime2ifc(value, "IfcDuration");
        }
      }
      (resourceTime[name] = value);
      if (((t: any) => !(t) ? t : util_constraint.getMetricConstraints(resource, "Usage.ScheduleWork"))((name === "ScheduleUsage"))?.length > 0) {
        const task = util_resource.getTaskAssignments(resource);
        if (task) {
          api_sequence_calculate_task_duration.calculateTaskDuration(this.file, task);
        }
      }
    }
  }

  getResource(resourceTime: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    return ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(this.file.getInverse(resourceTime)).filter((e: any) => e.isA("IfcResource")));
  }

}
