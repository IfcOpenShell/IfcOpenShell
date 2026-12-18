// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_task_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_resource_calculate_resource_usage from "../../api/resource/calculate_resource_usage.js";
import * as api_sequence_cascade_schedule from "../../api/sequence/cascade_schedule.js";
import * as temporal from "../../helpers/temporal.js";
import * as util_constraint from "../../util/constraint.js";
import * as util_date from "../../util/date.js";
import * as util_sequence from "../../util/sequence.js";

export function editTaskTime(file: ifcopenshell.File, taskTime: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(taskTime, attributes); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(taskTime: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
    let finish: any, newFinish: any, newStart: any, scheduleDuration: any, start: any;
    this.task_time = taskTime;
    this.task = this.getTask();
    this.calendar = util_sequence.deriveCalendar(this.task);
    scheduleDuration = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ScheduleDuration");
    if ((scheduleDuration && Object.keys(attributes).includes("ScheduleFinish"))) {
      delete attributes["ScheduleFinish"];
    }
    const durationType = ((d: any, k: any) => (k in Object(d) ? d[k] : this.task_time.DurationType))(attributes, "DurationType");
    finish = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ScheduleFinish");
    if (finish) {
      if ((typeof finish === "string")) {
        finish = temporal.Temporal.PlainDateTime.from(finish);
      }
      attributes["ScheduleFinish"] = temporal.Temporal.PlainDate.from(util_sequence.getSoonestWorkingDay(finish, durationType, this.calendar)).toPlainDateTime(new temporal.Temporal.PlainTime(17));
    }
    start = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ScheduleStart");
    if (start) {
      if ((typeof start === "string")) {
        start = temporal.Temporal.PlainDateTime.from(start);
      }
      attributes["ScheduleStart"] = temporal.Temporal.PlainDate.from(util_sequence.getSoonestWorkingDay(start, durationType, this.calendar)).toPlainDateTime(new temporal.Temporal.PlainTime(9));
    }
    for (let [name, value] of Object.entries<any>(attributes)) {
      if ((value != null)) {
        if ((name.includes("Start") || name.includes("Finish") || (name === "StatusTime"))) {
          value = util_date.datetime2ifc(value, "IfcDateTime");
        } else if (((name === "ScheduleDuration") || (name === "ActualDuration") || (name === "RemainingTime"))) {
          value = util_date.datetime2ifc(value, "IfcDuration");
        }
      }
      (this.task_time[name] = value);
    }
    newStart = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ScheduleStart");
    newFinish = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "ScheduleFinish");
    if ((Object.keys(attributes).includes("ScheduleDuration") && taskTime.ScheduleDuration && taskTime.ScheduleStart)) {
      this.calculateFinish();
    } else if ((newStart && taskTime.ScheduleDuration)) {
      this.calculateFinish();
    } else if ((newFinish && taskTime.ScheduleStart)) {
      this.calculateDuration();
    }
    if ((taskTime.ScheduleDuration && (Object.keys(attributes).includes("ScheduleStart") || Object.keys(attributes).includes("ScheduleFinish") || Object.keys(attributes).includes("ScheduleDuration")))) {
      api_sequence_cascade_schedule.cascadeSchedule(this.file, this.task);
    }
    if (taskTime.ScheduleDuration) {
      this.handleResourceCalculation();
    }
  }

  calculateFinish(): any {
    const finish = util_sequence.getStartOrFinishDate(util_date.ifc2datetime(this.task_time.ScheduleStart), util_date.ifc2datetime(this.task_time.ScheduleDuration), this.task_time.DurationType, this.calendar, { dateType: "FINISH" });
    this.task_time.ScheduleFinish = util_date.datetime2ifc(finish, "IfcDateTime");
    return null;
  }

  calculateDuration(): any {
    let finish: any, start: any;
    start = util_date.ifc2datetime(this.task_time.ScheduleStart);
    finish = util_date.ifc2datetime(this.task_time.ScheduleFinish);
    let currentDate = new temporal.Temporal.PlainDate(start.year, start.month, start.day);
    const finishDate = new temporal.Temporal.PlainDate(finish.year, finish.month, finish.day);
    let duration = Math.round((1) * 86400000000 + 0);
    while ((temporal.Temporal.PlainDate.compare(currentDate, finishDate) < 0)) {
      if (((this.task_time.DurationType === "ELAPSEDTIME") || !(this.calendar))) {
        duration += Math.round((1) * 86400000000 + 0);
      } else if (util_sequence.isWorkingDay(currentDate, this.calendar)) {
        duration += Math.round((1) * 86400000000 + 0);
      }
      currentDate = currentDate.add({ days: Math.floor((Math.round((1) * 86400000000 + 0)) / 86400000000) });
    }
    this.task_time.ScheduleDuration = util_date.datetime2ifc(duration, "IfcDuration");
    return null;
  }

  getTask(): ifcopenshell.EntityInstance {
    return ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(this.file.getInverse(this.task_time)).filter((e: any) => e.isA("IfcTask")));
  }

  handleResourceCalculation(): any {
    const resources = util_sequence.getTaskResources(this.task, { isRecursive: false });
    for (const resource of resources) {
      if (util_constraint.isAttributeLocked(resource, "Usage.ScheduleWork")) {
        api_resource_calculate_resource_usage.calculateResourceUsage(this.file, resource);
      }
    }
    return null;
  }

}
