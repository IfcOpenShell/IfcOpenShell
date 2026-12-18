// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/calculate_task_duration.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_add_task_time from "../../api/sequence/add_task_time.js";
import * as util_date from "../../util/date.js";
import * as util_element from "../../util/element.js";

export function calculateTaskDuration(file: ifcopenshell.File, task: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(task); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(task: ifcopenshell.EntityInstance): void {
    this.task = task;
    this.seconds_per_workday = this.calculateSecondsPerWorkday();
    const duration = this.calculateMaxResourceUsageDuration();
    if (duration) {
      this.setTaskDuration(duration);
    }
  }

  calculateSecondsPerWorkday(): number {
    let rel: any, workDayDuration: any;
    const getWorkSchedule = (task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null => {
      let rel: any;
      for (rel of (task.HasAssignments ?? [])) {
        if ((rel.isA("IfcRelAssignsToControl") && rel.RelatingControl.isA("IfcWorkSchedule"))) {
          return rel.RelatingControl;
        }
      }
      for (rel of (task.Nests ?? [])) {
        return getWorkSchedule(rel.RelatingObject);
      }
      return null;
    };

    const defaultSecondsPerWorkday = ((8 * 60) * 60);
    const workSchedule = getWorkSchedule(this.task);
    if (!(workSchedule)) {
      return defaultSecondsPerWorkday;
    }
    const psets = util_element.getPsets(workSchedule);
    if ((!(Object.keys(psets ?? {}).length > 0) || !Object.hasOwn(psets as object, "Pset_WorkControlCommon") || !Object.hasOwn(psets["Pset_WorkControlCommon"] as object, "WorkDayDuration"))) {
      return defaultSecondsPerWorkday;
    }
    workDayDuration = util_date.ifc2datetime(psets["Pset_WorkControlCommon"]["WorkDayDuration"]);
    return Math.floor((((workDayDuration) % 86400000000) + 86400000000) % 86400000000 / 1000000);
  }

  calculateMaxResourceUsageDuration(): number {
    let maxDuration = 0;
    for (const rel of (this.task.OperatesOn ?? [])) {
      for (const relatedObject of rel.RelatedObjects) {
        if (relatedObject.isA("IfcConstructionResource")) {
          const duration = this.calculateDurationInDays(relatedObject);
          if ((duration && (duration > maxDuration))) {
            maxDuration = duration;
          }
        }
      }
    }
    return maxDuration;
  }

  calculateDurationInDays(resource: ifcopenshell.EntityInstance): number | null {
    let scheduleDuration: any, scheduleSeconds: any;
    const isHourlyWork = (scheduleWork: string): boolean => {
      return scheduleWork.includes("T");
    };

    if ((!(resource.Usage) || !(resource.Usage.ScheduleWork))) {
      return null;
    }
    const scheduleUsage = (resource.Usage.ScheduleUsage || 1);
    scheduleDuration = util_date.ifc2datetime(resource.Usage.ScheduleWork);
    if (isHourlyWork(resource.Usage.ScheduleWork)) {
      scheduleSeconds = ((((Math.floor(scheduleDuration / 86400000000) * 24) * 60) * 60) + Math.floor((((scheduleDuration) % 86400000000) + 86400000000) % 86400000000 / 1000000));
    } else {
      const partialDays = (Math.floor((((scheduleDuration) % 86400000000) + 86400000000) % 86400000000 / 1000000) / ((24 * 60) * 60));
      scheduleSeconds = ((Math.floor(scheduleDuration / 86400000000) + partialDays) * this.seconds_per_workday);
    }
    return Math.ceil(((scheduleSeconds / this.seconds_per_workday) / scheduleUsage));
  }

  setTaskDuration(duration: number): void {
    let taskTime: any;
    if (!((taskTime = this.task.TaskTime))) {
      taskTime = api_sequence_add_task_time.addTaskTime(this.file, this.task);
    }
    taskTime.ScheduleDuration = `P${duration}D`;
  }

}
