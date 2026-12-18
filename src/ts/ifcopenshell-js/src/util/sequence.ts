// Transpiled from src/ifcopenshell-python/ifcopenshell/util/sequence.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as temporal from "../helpers/temporal.js";
import * as util_date from "../util/date.js";
import * as util_element from "../util/element.js";

export type DURATION_TYPE = "ELAPSEDTIME" | "WORKTIME" | "NOTDEFINED";

export type RECURRENCE_TYPE = "BY_DAY_COUNT" | "BY_WEEKDAY_COUNT" | "DAILY" | "MONTHLY_BY_DAY_OF_MONTH" | "MONTHLY_BY_POSITION" | "WEEKLY" | "YEARLY_BY_DAY_OF_MONTH" | "YEARLY_BY_POSITION";

export function deriveDate(task: ifcopenshell.EntityInstance, attributeName: string, options: { date?: any; isEarliest?: boolean; isLatest?: boolean; } = {}): temporal.Temporal.PlainDateTime | null {
  let { date = null, isEarliest = false, isLatest = false, } = options;
  let currentDate: any;
  if (task.TaskTime) {
    currentDate = (task.TaskTime[attributeName] ? util_date.ifc2datetime(task.TaskTime[attributeName]) : null);
    if (currentDate) {
      return currentDate;
    }
  }
  for (const subtask of getAllNestedTasks(task)) {
    currentDate = deriveDate(subtask, attributeName, { date, isEarliest, isLatest });
    if (isEarliest) {
      if ((currentDate && ((date == null) || (temporal.Temporal.PlainDateTime.compare(currentDate, date) < 0)))) {
        date = currentDate;
      }
    }
    if (isLatest) {
      if ((currentDate && ((date == null) || (temporal.Temporal.PlainDateTime.compare(currentDate, date) > 0)))) {
        date = currentDate;
      }
    }
  }
  return date;
}

export function deriveCalendar(task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  const calendar = getCalendar(task);
  if (calendar) {
    return calendar;
  }
  for (const rel of (task.Nests ?? [])) {
    return deriveCalendar(rel.RelatingObject);
  }
  return null;
}

export function getCalendar(task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  const calendar = (task.HasAssignments ?? []).filter((rel: any) => (rel.isA("IfcRelAssignsToControl") && rel.RelatingControl.isA("IfcWorkCalendar"))).map((rel: any) => (rel.RelatingControl));
  if (calendar.length > 0) {
    return calendar[0];
  }
  return null;
}

export function countWorkingDays(start: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), finish: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), calendar: ifcopenshell.EntityInstance): number {
  let result = 0;
  if ((temporal.Temporal.PlainDate.compare(start, finish) === 0)) {
    return 0;
  }
  let currentDate = new temporal.Temporal.PlainDate(start.year, start.month, start.day);
  const finishDate = new temporal.Temporal.PlainDate(finish.year, finish.month, finish.day);
  while ((temporal.Temporal.PlainDate.compare(currentDate, finishDate) <= 0)) {
    if ((calendar && calendar.WorkingTimes?.length > 0 && isWorkingDay(currentDate, calendar))) {
      result += 1;
    } else if ((!(calendar) || !(isCalendarApplicable(currentDate, calendar)))) {
      result += 1;
    }
    currentDate = currentDate.add({ days: Math.floor((Math.round((1) * 86400000000 + 0)) / 86400000000) });
  }
  return result;
}

export function getStartOrFinishDate(start: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), duration: any, durationType: string, calendar: ifcopenshell.EntityInstance, options: { dateType?: string; } = {}): any {
  let { dateType = "FINISH", } = options;
  if (!(Math.floor(duration / 86400000000))) {
    return start;
  }
  const months = Math.trunc(Number(("months" in Object(duration) ? duration["months"] : 0)));
  const years = Math.trunc(Number(("years" in Object(duration) ? duration["years"] : 0)));
  const totalDuration = ((Math.floor(duration / 86400000000) + (months * 30)) + ((years * 12) * 30));
  duration = Math.round(((totalDuration - 1)) * 86400000000 + 0);
  if ((dateType === "START")) {
    duration = (-duration);
  }
  const result = offsetDate(start, duration, durationType, calendar);
  if ((dateType === "START")) {
    return temporal.Temporal.PlainDate.from(result).toPlainDateTime(new temporal.Temporal.PlainTime(9));
  }
  return temporal.Temporal.PlainDate.from(result).toPlainDateTime(new temporal.Temporal.PlainTime(17));
}

export function offsetDate(start: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), duration: number, durationType: string, calendar: ifcopenshell.EntityInstance): any {
  let currentDate = start;
  const months = ("months" in Object(duration) ? duration["months"] : 0);
  const years = ("years" in Object(duration) ? duration["years"] : 0);
  let absDuration = Math.abs(((Math.floor(duration / 86400000000) + (months * 30)) + ((years * 12) * 30)));
  const dateOffset = Math.round((((Math.floor(duration / 86400000000) > 0) ? 1 : (-1))) * 86400000000 + 0);
  while ((absDuration > 0)) {
    if (((durationType === "ELAPSEDTIME") || !(isCalendarApplicable(currentDate, calendar)))) {
      absDuration -= 1;
    } else if (isWorkingDay(currentDate, calendar)) {
      absDuration -= 1;
    }
    currentDate = currentDate.add({ days: Math.floor((dateOffset) / 86400000000) });
  }
  if ((Math.floor(duration / 86400000000) > 0)) {
    currentDate = getSoonestWorkingDay(currentDate, durationType, calendar);
  } else {
    currentDate = getRecentWorkingDay(currentDate, durationType, calendar);
  }
  return currentDate;
}

export function getSoonestWorkingDay(start: any, durationType: string, calendar: ifcopenshell.EntityInstance): any {
  if (((durationType === "ELAPSEDTIME") || !(isCalendarApplicable(start, calendar)))) {
    return start;
  }
  while (!(isWorkingDay(start, calendar))) {
    if (!(isCalendarApplicable(start, calendar))) {
      break;
    }
    start = start.add({ days: Math.floor((Math.round((1) * 86400000000 + 0)) / 86400000000) });
  }
  return start;
}

export function getRecentWorkingDay(start: any, durationType: string, calendar: ifcopenshell.EntityInstance): any {
  if (((durationType === "ELAPSEDTIME") || !(isCalendarApplicable(start, calendar)))) {
    return start;
  }
  while (!(isWorkingDay(start, calendar))) {
    if (!(isCalendarApplicable(start, calendar))) {
      break;
    }
    start = start.add({ days: Math.floor(-(Math.round((1) * 86400000000 + 0)) / 86400000000) });
  }
  return start;
}

export function isWorkingDay(day: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), calendar: ifcopenshell.EntityInstance): boolean {
  let workTime: any;
  let isWorkingDay = false;
  for (workTime of (calendar.WorkingTimes ?? [])) {
    if (isWorkTimeApplicableToDay(workTime, day)) {
      isWorkingDay = true;
      break;
    }
  }
  if (!(isWorkingDay)) {
    return isWorkingDay;
  }
  for (workTime of (calendar.ExceptionTimes ?? [])) {
    if (isWorkTimeApplicableToDay(workTime, day)) {
      isWorkingDay = false;
      break;
    }
  }
  return isWorkingDay;
}

export function isCalendarApplicable(day: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), calendar: ifcopenshell.EntityInstance): boolean {
  if ((!(calendar) || !(calendar.WorkingTimes?.length > 0))) {
    return false;
  }
  let isApplicable = false;
  for (const workTime of (calendar.WorkingTimes ?? [])) {
    if (isDayInWorkTime(day, workTime)) {
      isApplicable = true;
      break;
    }
  }
  return isApplicable;
}

export function isDayInWorkTime(day: any, workTime: ifcopenshell.EntityInstance): boolean {
  let finish: any, finishDate: any, start: any, startDate: any;
  let isDayInWorkTime = true;
  if ((day instanceof temporal.Temporal.PlainDateTime)) {
    day = new temporal.Temporal.PlainDate(day.year, day.month, day.day);
  }
  if ((start = (workTime.get(4) as any))) {
    startDate = util_date.ifc2datetime(start);
    if ((temporal.Temporal.PlainDate.compare(day, startDate) > 0)) {
      isDayInWorkTime = true;
    } else {
      isDayInWorkTime = false;
    }
  }
  if ((finish = (workTime.get(5) as any))) {
    finishDate = util_date.ifc2datetime(finish);
    if ((temporal.Temporal.PlainDate.compare(day, finishDate) < 0)) {
      isDayInWorkTime = true;
    } else {
      isDayInWorkTime = false;
    }
  }
  return isDayInWorkTime;
}

export function isWorkTimeApplicableToDay(workTime: ifcopenshell.EntityInstance, day: any): boolean {
  let dayComponents: any, monthComponents: any, recurrenceType: any, weekdayComponents: any;
  if (!(isDayInWorkTime(day, workTime))) {
    return false;
  }
  if (!(workTime.RecurrencePattern)) {
    return true;
  }
  if ((day instanceof temporal.Temporal.PlainDateTime)) {
    day = new temporal.Temporal.PlainDate(day.year, day.month, day.day);
  }
  const recurrence = workTime.RecurrencePattern;
  recurrenceType = recurrence.RecurrenceType;
  dayComponents = recurrence.DayComponent;
  weekdayComponents = recurrence.WeekdayComponent;
  monthComponents = recurrence.MonthComponent;
  if ((recurrenceType === "DAILY")) {
    if ((!(recurrence.Interval) && !(recurrence.Occurrences))) {
      return true;
    }
    if (!((workTime.get(4) as any))) {
      return false;
    }
    return false;
  } else if ((recurrenceType === "WEEKLY")) {
    if ((!(recurrence.Interval) && !(recurrence.Occurrences))) {
      return weekdayComponents.includes(((day.dayOfWeek - 1) + 1));
    }
    if (!((workTime.get(4) as any))) {
      return false;
    }
    return false;
  } else if ((recurrenceType === "MONTHLY_BY_DAY_OF_MONTH")) {
    if ((!(recurrence.Interval) && !(recurrence.Occurrences))) {
      return dayComponents.includes(day.day);
    }
    return false;
  } else if ((recurrenceType === "MONTHLY_BY_POSITION")) {
    if ((!(recurrence.Interval) && !(recurrence.Occurrences))) {
      return (weekdayComponents.includes(((day.dayOfWeek - 1) + 1)) && ((Math.floor((day.day / 7)) + 1) === recurrence["Position"]));
    }
    return false;
  } else if ((recurrenceType === "YEARLY_BY_DAY_OF_MONTH")) {
    if ((!(recurrence.Interval) && !(recurrence.Occurrences))) {
      return (monthComponents.includes(day.month) && dayComponents.includes(day.day));
    }
    return false;
  } else if ((recurrenceType === "YEARLY_BY_POSITION")) {
    if ((!(recurrence.Interval) && !(recurrence.Occurrences))) {
      return (monthComponents.includes(day.month) && weekdayComponents.includes(((day.dayOfWeek - 1) + 1)) && ((Math.floor((day.day / 7)) + 1) === recurrence.Position));
    }
    return false;
  }
  return null;
}

export function getTaskWorkSchedule(task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  const parentTask = getParentTask(task);
  if (parentTask) {
    return (getTaskWorkSchedule(parentTask) || getTaskWorkSchedule(task));
  } else {
    for (const rel of task.HasAssignments) {
      if ((rel.isA("IfcRelAssignsToControl") && rel.RelatingControl.isA("IfcWorkSchedule"))) {
        return rel.RelatingControl;
      }
    }
    return null;
  }
  return null;
}

export function getNestedTasks(task: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return util_element.getComponents(task).filter((obj: any) => obj.isA("IfcTask"));
}

export function getParentTask(task: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let obj: any;
  const nests = task.Nests;
  if ((nests.length > 0 && (obj = nests[0].RelatingObject).isA("IfcTask"))) {
    return obj;
  }
  return null;
}

export function getAllNestedTasks(task: ifcopenshell.EntityInstance): any[] {
  const yielded: any[] = [];
  for (const nestedTask of getNestedTasks(task)) {
    yielded.push(nestedTask);
    yielded.push(...getAllNestedTasks(nestedTask));
  }
  return yielded;
}

export function getWorkScheduleTasks(workSchedule: ifcopenshell.EntityInstance): any[] {
  const yielded: any[] = [];
  for (const rootTask of getRootTasks(workSchedule)) {
    yielded.push(rootTask);
    yielded.push(...getAllNestedTasks(rootTask));
  }
  return yielded;
}

export function getRootTasks(workSchedule: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return Array.from<any>(workSchedule.Controls).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((obj: any) => obj.isA("IfcTask")).map((obj: any) => (obj)));
}

export function guessDateRange(workSchedule: ifcopenshell.EntityInstance): any {
  let task: any;
  let earliest = null;
  let latest = null;
  const rootTasks = getRootTasks(workSchedule);
  const tasksWithAssignements = [];
  for (task of rootTasks) {
    if ((hasTaskOutputs(task) || hasTaskInputs(task))) {
      tasksWithAssignements.push(task);
    }
    for (const subTask of getAllNestedTasks(task)) {
      if ((hasTaskOutputs(subTask) || hasTaskInputs(subTask))) {
        tasksWithAssignements.push(subTask);
      }
    }
  }
  for (task of tasksWithAssignements) {
    const derivedStart = deriveDate(task, "ScheduleStart", { isEarliest: true });
    const derivedFinish = deriveDate(task, "ScheduleFinish", { isLatest: true });
    if ((derivedStart && (!(earliest) || (temporal.Temporal.PlainDateTime.compare(derivedStart, earliest) < 0)))) {
      earliest = derivedStart;
    }
    if ((derivedFinish && (!(latest) || (temporal.Temporal.PlainDateTime.compare(derivedFinish, latest) > 0)))) {
      latest = derivedFinish;
    }
  }
  return [earliest, latest];
}

export function getTaskOutputs(task: ifcopenshell.EntityInstance, options: { isRecursive?: boolean; } = {}): Set<ifcopenshell.EntityInstance> {
  let { isRecursive = false, } = options;
  if (isRecursive) {
    return new Set<any>(Array.from<any>([...[task], ...Array.from<any>(getAllNestedTasks(task))]).flatMap((subtask: any) => Array.from<any>(getTaskOutputs(subtask)).map((o: any) => (o))));
  }
  return new Set<any>(Array.from<any>(task.HasAssignments).filter((rel: any) => rel.isA("IfcRelAssignsToProduct")).map((rel: any) => (rel.RelatingProduct)));
}

export function getTaskInputs(task: ifcopenshell.EntityInstance, options: { isRecursive?: boolean; } = {}): Set<ifcopenshell.EntityInstance> {
  let { isRecursive = false, } = options;
  if (isRecursive) {
    return new Set<any>(Array.from<any>([...[task], ...Array.from<any>(getAllNestedTasks(task))]).flatMap((subtask: any) => Array.from<any>(getTaskInputs(subtask)).map((o: any) => (o))));
  }
  return new Set<any>(Array.from<any>(task.OperatesOn).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((o: any) => o.isA("IfcProduct")).map((o: any) => (o))));
}

export function getTaskResources(task: ifcopenshell.EntityInstance, options: { isRecursive?: boolean; } = {}): Set<ifcopenshell.EntityInstance> {
  let { isRecursive = false, } = options;
  if (isRecursive) {
    return new Set<any>(Array.from<any>([...[task], ...Array.from<any>(getAllNestedTasks(task))]).flatMap((subtask: any) => Array.from<any>(getTaskResources(subtask)).map((r: any) => (r))));
  }
  return new Set<any>(Array.from<any>(task.OperatesOn).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((o: any) => o.isA("IfcResource")).map((o: any) => (o))));
}

export function hasTaskOutputs(task: ifcopenshell.EntityInstance): boolean {
  return (getTaskOutputs(task).size > 0);
}

export function hasTaskInputs(task: ifcopenshell.EntityInstance): boolean {
  return (getTaskInputs(task).size > 0);
}

export function getTasksForProduct(product: ifcopenshell.EntityInstance, options: { schedule?: ifcopenshell.EntityInstance | null; } = {}): [Array<ifcopenshell.EntityInstance>, Array<ifcopenshell.EntityInstance>] {
  let { schedule = null, } = options;
  let inputs = product.HasAssignments.filter((assignement: any) => (assignement.isA("IfcRelAssignsToProcess") && assignement.RelatingProcess.isA("IfcTask"))).map((assignement: any) => (assignement.RelatingProcess));
  let outputs = Array.from<any>(product.ReferencedBy).filter((ref: any) => ref.isA("IfcRelAssignsToProduct")).flatMap((ref: any) => Array.from<any>(ref.RelatedObjects).filter((obj: any) => obj.isA("IfcTask")).map((obj: any) => (obj)));
  if (schedule) {
    inputs = inputs.filter((task: any) => (getTaskWorkSchedule(task).id() === schedule.id()));
    outputs = outputs.filter((task: any) => (getTaskWorkSchedule(task).id() === schedule.id()));
  }
  return [inputs, outputs];
}

export function getSequenceAssignment(task: ifcopenshell.EntityInstance, options: { sequence?: string; } = {}): Array<ifcopenshell.EntityInstance> {
  let { sequence = "successor", } = options;
  let relationshipAttr: any;
  if ((sequence === "successor")) {
    relationshipAttr = "IsPredecessorTo";
  } else if ((sequence === "predecessor")) {
    relationshipAttr = "IsSuccessorFrom";
  } else {
    return [];
  }
  const relationship = (relationshipAttr in Object(task) ? task[relationshipAttr] : null);
  if (relationship) {
    return relationship;
  }
  for (const rel of (task.Nests ?? [])) {
    const result = getSequenceAssignment(rel.RelatingObject, { sequence });
    if (result.length > 0) {
      return result;
    }
  }
  return [];
}

export function getRelatedProducts(options: { relatingProduct?: ifcopenshell.EntityInstance | null; relatedObject?: ifcopenshell.EntityInstance | null; } = {}): Set<ifcopenshell.EntityInstance> {
  let { relatingProduct = null, relatedObject = null, } = options;
  if (!((relatingProduct || relatedObject))) throw new Error("Either relating_product or related_object must be provided.");
  const products = new Set<any>();
  if ((!(relatedObject) && relatingProduct)) {
    for (const reference of relatingProduct.ReferencedBy) {
      if (reference.isA("IfcRelAssignsToProduct")) {
        relatedObject = reference.RelatedObjects[0];
      }
    }
  }
  if (relatedObject) {
    const assignments = relatedObject.HasAssignments;
    for (const assignment of assignments) {
      if (assignment.isA("IfcRelAssignsToProduct")) {
        products.add(assignment.RelatingProduct.id());
      }
    }
  }
  return products;
}
