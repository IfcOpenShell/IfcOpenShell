// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/cascade_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";
import * as util_date from "../../util/date.js";
import * as util_sequence from "../../util/sequence.js";

export function cascadeSchedule(file: ifcopenshell.File, task: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(task); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(task: ifcopenshell.EntityInstance): any {
    this.calendar_cache = new Map<any, any>();
    this.cascadeTask(task, { isFirstTask: true });
    return null;
  }

  cascadeTask(task: ifcopenshell.EntityInstance, options: { isFirstTask?: boolean; taskSequence?: Array<ifcopenshell.EntityInstance> | null; } = {}): void {
    let { isFirstTask = false, taskSequence = null, } = options;
    let days: any, duration: any, durationType: any, finish: any, finishIfc: any, finishes: any, potentialFinish: any, predecessorDuration: any, rel: any, start: any, startIfc: any, starts: any;
    if ((taskSequence == null)) {
      taskSequence = [];
    }
    if (taskSequence.includes(task)) {
      console.log("Warning! Recursive sequence is as follows:");
      for (const [i, debugTask] of Array.from<any>(taskSequence).entries()) {
        if ((i === 0)) {
          console.log("Starting at", debugTask);
        } else {
          console.log("... is a predecessor to ...", debugTask);
        }
      }
      console.log("... which is cyclically a predecessor to ...", task);
      throw new Error("Recursive tasks found. Could not cascade schedule.");
    }
    if (!(task.TaskTime)) {
      return null;
    }
    duration = (task.TaskTime.ScheduleDuration ? util_date.ifc2datetime(task.TaskTime.ScheduleDuration) : Math.round(0));
    finishes = [];
    starts = [];
    for (rel of util_sequence.getSequenceAssignment(task, { sequence: "predecessor" })) {
      const predecessor = rel.RelatingProcess;
      predecessorDuration = ((predecessor.TaskTime && predecessor.TaskTime.ScheduleDuration) ? util_date.ifc2datetime(predecessor.TaskTime.ScheduleDuration) : Math.round(0));
      if ((rel.SequenceType === "FINISH_START")) {
        finish = this.getTaskTimeAttribute(predecessor, "ScheduleFinish");
        if (!(finish)) {
          continue;
        }
        days = ((Math.floor(predecessorDuration / 86400000000) === 0) ? 0 : 1);
        durationType = "WORKTIME";
        if (rel.TimeLag) {
          days += this.getLagDays(rel.TimeLag, predecessorDuration);
          durationType = rel.TimeLag.DurationType;
        }
        if (days) {
          starts.push(temporal.Temporal.PlainDate.from(this.offsetDate(finish, days, durationType, this.getCalendar(task))).toPlainDateTime(new temporal.Temporal.PlainTime(9)));
          starts.push(temporal.Temporal.PlainDate.from(this.offsetDate(finish, days, durationType, this.getCalendar(predecessor))).toPlainDateTime(new temporal.Temporal.PlainTime(9)));
        } else {
          starts.push(finish);
        }
      } else if ((rel.SequenceType === "START_START")) {
        start = this.getTaskTimeAttribute(predecessor, "ScheduleStart");
        if (!(start)) {
          continue;
        }
        if (rel.TimeLag) {
          days = this.getLagDays(rel.TimeLag, predecessorDuration);
          durationType = rel.TimeLag.DurationType;
          starts.push(this.offsetDate(start, days, durationType, this.getCalendar(task)));
          starts.push(this.offsetDate(start, days, durationType, this.getCalendar(predecessor)));
        } else {
          starts.push(start);
        }
      } else if ((rel.SequenceType === "FINISH_FINISH")) {
        finish = this.getTaskTimeAttribute(predecessor, "ScheduleFinish");
        if (!(finish)) {
          continue;
        }
        if (rel.TimeLag) {
          days = this.getLagDays(rel.TimeLag, predecessorDuration);
          durationType = rel.TimeLag.DurationType;
          finishes.push(this.offsetDate(finish, days, durationType, this.getCalendar(task)));
          finishes.push(this.offsetDate(finish, days, durationType, this.getCalendar(predecessor)));
        } else {
          finishes.push(finish);
        }
      } else if ((rel.SequenceType === "START_FINISH")) {
        start = this.getTaskTimeAttribute(predecessor, "ScheduleStart");
        if (!(start)) {
          continue;
        }
        days = (-1);
        durationType = "WORKTIME";
        if (rel.TimeLag) {
          days += this.getLagDays(rel.TimeLag, predecessorDuration);
          durationType = rel.TimeLag.DurationType;
        }
        if ((days || rel.TimeLag)) {
          finishes.push(temporal.Temporal.PlainDate.from(this.offsetDate(start, days, durationType, this.getCalendar(task))).toPlainDateTime(new temporal.Temporal.PlainTime(17)));
          finishes.push(temporal.Temporal.PlainDate.from(this.offsetDate(start, days, durationType, this.getCalendar(predecessor))).toPlainDateTime(new temporal.Temporal.PlainTime(17)));
        } else {
          finishes.push(start);
        }
      }
    }
    if ((!(starts.length > 0) ? starts : finishes).length > 0) {
      start = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...starts]);
      finish = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...finishes]);
      potentialFinish = util_sequence.getStartOrFinishDate(start, duration, task.TaskTime.DurationType, this.getCalendar(task), { dateType: "FINISH" });
      if ((temporal.Temporal.PlainDateTime.compare(potentialFinish, finish) > 0)) {
        startIfc = util_date.datetime2ifc(start, "IfcDateTime");
        if (((task.TaskTime.ScheduleStart === startIfc) && !(isFirstTask))) {
          return null;
        }
        task.TaskTime.ScheduleStart = startIfc;
        task.TaskTime.ScheduleFinish = util_date.datetime2ifc(potentialFinish, "IfcDateTime");
      } else {
        finishIfc = util_date.datetime2ifc(finish, "IfcDateTime");
        if (((task.TaskTime.ScheduleFinish === finishIfc) && !(isFirstTask))) {
          return null;
        }
        task.TaskTime.ScheduleFinish = finishIfc;
        task.TaskTime.ScheduleStart = util_date.datetime2ifc(util_sequence.getStartOrFinishDate(finish, duration, task.TaskTime.DurationType, this.getCalendar(task), { dateType: "START" }), "IfcDateTime");
      }
    } else if (finishes.length > 0) {
      finish = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...finishes]);
      finishIfc = util_date.datetime2ifc(finish, "IfcDateTime");
      if (((task.TaskTime.ScheduleFinish === finishIfc) && !(isFirstTask))) {
        return null;
      }
      task.TaskTime.ScheduleFinish = finishIfc;
      task.TaskTime.ScheduleStart = util_date.datetime2ifc(util_sequence.getStartOrFinishDate(finish, duration, task.TaskTime.DurationType, this.getCalendar(task), { dateType: "START" }), "IfcDateTime");
    } else if (starts.length > 0) {
      start = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...starts]);
      startIfc = util_date.datetime2ifc(start, "IfcDateTime");
      if (((task.TaskTime.ScheduleStart === startIfc) && !(isFirstTask))) {
        return null;
      }
      task.TaskTime.ScheduleStart = startIfc;
      task.TaskTime.ScheduleFinish = util_date.datetime2ifc(util_sequence.getStartOrFinishDate(start, duration, task.TaskTime.DurationType, this.getCalendar(task), { dateType: "FINISH" }), "IfcDateTime");
    }
    for (rel of task.IsPredecessorTo) {
      this.cascadeTask(rel.RelatedProcess, { taskSequence: [...taskSequence, ...[task]] });
    }
    for (rel of task.IsNestedBy) {
      (rel.RelatedObjects ?? []).map((nestedTask: any) => (this.cascadeTask(nestedTask, { taskSequence: [...taskSequence, ...[task]] })));
    }
  }

  getLagDays(lagTime: ifcopenshell.EntityInstance, predecessorDuration: number): number {
    if (lagTime.LagValue.isA("IfcDuration")) {
      return this.getLagTimeDays(lagTime);
    }
    return (Math.floor(predecessorDuration / 86400000000) * lagTime.LagValue.wrappedValue);
  }

  getLagTimeDays(lagTime: ifcopenshell.EntityInstance): number {
    let lag: any;
    lag = util_date.ifc2datetime(lagTime.LagValue.wrappedValue);
    return Math.floor(lag / 86400000000);
  }

  getCalendar(task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    if (!this.calendar_cache.has(task.id())) {
      this.calendar_cache.set(task.id(), util_sequence.deriveCalendar(task));
    }
    return this.calendar_cache.get(task.id());
  }

  offsetDate(date: temporal.Temporal.PlainDateTime, days: any, durationType: string, calendar: ifcopenshell.EntityInstance): temporal.Temporal.PlainDateTime {
    return util_sequence.offsetDate(date, Math.round((days) * 86400000000 + 0), durationType, calendar);
  }

  getTaskTimeAttribute(task: ifcopenshell.EntityInstance, attribute: string): temporal.Temporal.PlainDateTime | null {
    if (task.TaskTime) {
      const value = task.TaskTime[attribute];
      if (value) {
        return util_date.ifc2datetime(value);
      }
    }
    return null;
  }

}
