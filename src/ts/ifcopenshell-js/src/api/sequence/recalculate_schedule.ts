// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/recalculate_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_edit_task_time from "../../api/sequence/edit_task_time.js";
import * as temporal from "../../helpers/temporal.js";
import * as util_date from "../../util/date.js";
import * as util_sequence from "../../util/sequence.js";

export function recalculateSchedule(file: ifcopenshell.File, workSchedule: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(workSchedule); return; }
}

export type NodeId = number | string;

export type NodeData = {
  duration?: number;
  duration_type?: string;
  calendar?: ifcopenshell.EntityInstance | null;
  early_start?: temporal.Temporal.PlainDateTime;
  early_finish?: temporal.Temporal.PlainDateTime;
  late_start?: temporal.Temporal.PlainDateTime;
  late_finish?: temporal.Temporal.PlainDateTime;
  total_float?: number;
  free_float?: number;
};

export type EdgeData = {
  lag_time: number;
  type: string;
};

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(workSchedule: ifcopenshell.EntityInstance): void {
    let pendingNode: any, remainingNodes: any;
    this.work_schedule = workSchedule;
    this.start_dates = [];
    this.buildNetworkGraph();
    if (!(this.start_dates.length > 0)) {
      return null;
    }
    let isCyclic = false;
    let attempts = 0;
    this.pending_nodes = new Set<any>([...this.nodes.keys()]);
    let maxWorstCaseAttempts = (this.pending_nodes.size ** 2);
    while ((this.pending_nodes?.size ?? 0) > 0) {
      attempts += 1;
      remainingNodes = new Set<any>();
      for (pendingNode of this.pending_nodes) {
        if (!(this.forwardPass(pendingNode))) {
          remainingNodes.add(pendingNode);
        }
      }
      this.pending_nodes = remainingNodes;
      const maxRemainingAttempts = (this.pending_nodes.size ** 2);
      if ((maxRemainingAttempts < maxWorstCaseAttempts)) {
        maxWorstCaseAttempts = maxRemainingAttempts;
        attempts = 0;
      }
      if ((attempts > maxWorstCaseAttempts)) {
        isCyclic = true;
        break;
      }
    }
    if (isCyclic) {
      throw new Error("Task graph is cyclic and so critical path method cannot be performed.");
    }
    this.pending_nodes = new Set<any>([...this.nodes.keys()]);
    while ((this.pending_nodes?.size ?? 0) > 0) {
      remainingNodes = new Set<any>();
      for (pendingNode of this.pending_nodes) {
        if (!(this.backwardPass(pendingNode))) {
          remainingNodes.add(pendingNode);
        }
      }
      this.pending_nodes = remainingNodes;
    }
    this.updateTaskTimes();
  }

  buildNetworkGraph(): void {
    this.sequence_type_map = ({ "null": "FS", "START_START": "SS", "START_FINISH": "SF", "FINISH_START": "FS", "FINISH_FINISH": "FF", "USERDEFINED": "FS", "NOTDEFINED": "FS" });
    this.nodes = new Map<any, any>();
    this.successors = new Map<any, any>();
    this.predecessors = new Map<any, any>();
    this.edges = [];
    this.addGraphNode("start", ({ "duration": 0, "duration_type": "ELAPSEDTIME", "calendar": null }));
    this.addGraphNode("finish", ({ "duration": 0, "duration_type": "ELAPSEDTIME", "calendar": null }));
    for (const rel of this.work_schedule.Controls) {
      for (const relatedObject of rel.RelatedObjects) {
        if (!(relatedObject.isA("IfcTask"))) {
          continue;
        }
        this.addNode(relatedObject);
      }
    }
    for (const [predecessor, successor, edge] of this.edges) {
      this.addGraphNode(predecessor, ({  }));
      this.addGraphNode(successor, ({  }));
      if (this.successors.get(predecessor).has(successor)) {
        Object.assign(this.successors.get(predecessor).get(successor), edge);
      } else {
        this.successors.get(predecessor).set(successor, edge);
        this.predecessors.get(successor).set(predecessor, edge);
      }
    }
  }

  addGraphNode(node: NodeId, data: NodeData): void {
    Object.assign((this.nodes.has(node) ? this.nodes : this.nodes.set(node, ({  }))).get(node), data);
    (this.successors.has(node) ? this.successors : this.successors.set(node, new Map<any, any>())).get(node);
    (this.predecessors.has(node) ? this.predecessors : this.predecessors.set(node, new Map<any, any>())).get(node);
  }

  addNode(task: ifcopenshell.EntityInstance): void {
    let duration: any, durationType: any, rel: any, scheduleDuration: any;
    if (task.IsNestedBy.length > 0) {
      for (rel of task.IsNestedBy) {
        rel.RelatedObjects.map((o: any) => (this.addNode(o)));
      }
      return null;
    }
    if ((task.TaskTime && task.TaskTime.ScheduleDuration)) {
      scheduleDuration = util_date.ifc2datetime(task.TaskTime.ScheduleDuration);
      duration = Math.floor(scheduleDuration / 86400000000);
      durationType = task.TaskTime.DurationType;
    } else {
      duration = 0;
      durationType = "ELAPSEDTIME";
    }
    this.addGraphNode(task.id(), ({ "duration": duration, "duration_type": durationType, "calendar": util_sequence.deriveCalendar(task) }));
    this.edges.push(...(util_sequence.getSequenceAssignment(task, { sequence: "predecessor" }).map((rel: any) => ([rel.RelatingProcess.id(), task.id(), ({ "lag_time": (!(rel.TimeLag) ? 0 : Math.floor((util_date.ifc2datetime(rel.TimeLag.LagValue.wrappedValue) as number) / 86400000000)), "type": this.sequence_type_map[rel.SequenceType] })])) as any));
    const predecessorTypes = util_sequence.getSequenceAssignment(task, { sequence: "predecessor" }).map((rel: any) => (rel.SequenceType));
    const successorTypes = util_sequence.getSequenceAssignment(task, { sequence: "successor" }).map((rel: any) => (rel.SequenceType));
    if (!(predecessorTypes.length > 0)) {
      this.edges.push(["start", task.id(), ({ "lag_time": 0, "type": "FS" })]);
      if ((task.TaskTime && task.TaskTime.ScheduleStart)) {
        this.start_dates.push(util_date.ifc2datetime(task.TaskTime.ScheduleStart));
        this.nodes.get(task.id())["early_start"] = util_date.ifc2datetime(task.TaskTime.ScheduleStart);
      }
    }
    if (!(successorTypes.length > 0)) {
      this.edges.push([task.id(), "finish", ({ "lag_time": 0, "type": "FF" })]);
    }
  }

  updateTaskTimes(): void {
    for (const ifcDefinitionId of [...this.nodes.keys()]) {
      if ((typeof ifcDefinitionId === "string")) {
        continue;
      }
      const data = this.nodes.get(ifcDefinitionId);
      const task = this.file.byId(ifcDefinitionId);
      if (!(task.TaskTime)) {
        continue;
      }
      api_sequence_edit_task_time.editTaskTime(this.file, task.TaskTime, ({ "FreeFloat": util_date.datetime2ifc(data["free_float"], "IfcDuration"), "TotalFloat": util_date.datetime2ifc(data["total_float"], "IfcDuration"), "IsCritical": (Math.floor(data["total_float"] / 86400000000) === 0), "EarlyStart": util_date.datetime2ifc(data["early_start"], "IfcDateTime"), "EarlyFinish": util_date.datetime2ifc(data["early_finish"], "IfcDateTime"), "LateStart": util_date.datetime2ifc(data["late_start"], "IfcDateTime"), "LateFinish": util_date.datetime2ifc(data["late_finish"], "IfcDateTime") }));
    }
  }

  offsetDate(date: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), days: number, node: NodeData): temporal.Temporal.PlainDateTime {
    return util_sequence.offsetDate(date, Math.round((days) * 86400000000 + 0), node["duration_type"], node["calendar"]);
  }

  forwardPass(node: NodeId): boolean {
    let days: any, finish: any, finishes: any, potentialFinish: any, start: any, starts: any;
    const successors = Array.from<any>([...this.successors.get(node).keys()]);
    const predecessors = Array.from<any>([...this.predecessors.get(node).keys()]);
    const data = this.nodes.get(node);
    if ((node === "start")) {
      data["early_start"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: min() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) < 0 ? y : x))([...this.start_dates]);
    } else {
      finishes = [];
      starts = [];
      if (((data["early_start"] ?? null) != null)) {
        data["early_finish"] = util_sequence.getStartOrFinishDate(data["early_start"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "FINISH" });
        return true;
      }
      for (const predecessor of predecessors) {
        const predecessorData = this.nodes.get(predecessor);
        const edge = this.successors.get(predecessor).get(node);
        if ((edge["type"] === "FS")) {
          finish = (predecessorData["early_finish"] ?? null);
          if ((finish == null)) {
            return null;
          }
          days = ((predecessorData["duration"] === 0) ? 0 : 1);
          if (edge["lag_time"]) {
            days += edge["lag_time"];
          }
          if (days) {
            starts.push(temporal.Temporal.PlainDate.from(this.offsetDate(finish, days, data)).toPlainDateTime(new temporal.Temporal.PlainTime(9)));
            starts.push(temporal.Temporal.PlainDate.from(this.offsetDate(finish, days, predecessorData)).toPlainDateTime(new temporal.Temporal.PlainTime(9)));
          } else {
            starts.push(finish);
          }
        } else if ((edge["type"] === "SS")) {
          start = (predecessorData["early_start"] ?? null);
          if ((start == null)) {
            return null;
          }
          if (edge["lag_time"]) {
            starts.push(this.offsetDate(start, edge["lag_time"], data));
            starts.push(this.offsetDate(start, edge["lag_time"], predecessorData));
          } else {
            starts.push(start);
          }
        } else if ((edge["type"] === "FF")) {
          finish = (predecessorData["early_finish"] ?? null);
          if ((finish == null)) {
            return null;
          }
          if (edge["lag_time"]) {
            finishes.push(this.offsetDate(finish, edge["lag_time"], data));
            finishes.push(this.offsetDate(finish, edge["lag_time"], predecessorData));
          } else {
            finishes.push(finish);
          }
        } else if ((edge["type"] === "SF")) {
          start = (predecessorData["early_start"] ?? null);
          if ((start == null)) {
            return null;
          }
          days = (-1);
          if (edge["lag_time"]) {
            days += edge["lag_time"];
          }
          if ((days || edge["lag_time"])) {
            finishes.push(temporal.Temporal.PlainDate.from(this.offsetDate(start, days, data)).toPlainDateTime(new temporal.Temporal.PlainTime(17)));
            finishes.push(temporal.Temporal.PlainDate.from(this.offsetDate(start, days, predecessorData)).toPlainDateTime(new temporal.Temporal.PlainTime(17)));
          } else {
            finishes.push(start);
          }
        }
      }
      if ((!(starts.length > 0) ? starts : finishes).length > 0) {
        data["early_start"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...starts]);
        data["early_finish"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...finishes]);
        potentialFinish = util_sequence.getStartOrFinishDate(data["early_start"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "FINISH" });
        if ((temporal.Temporal.PlainDateTime.compare(potentialFinish, data["early_finish"]) > 0)) {
          data["early_finish"] = potentialFinish;
        } else {
          data["early_start"] = util_sequence.getStartOrFinishDate(data["early_finish"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "START" });
        }
      } else if (finishes.length > 0) {
        data["early_finish"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...finishes]);
      } else if (starts.length > 0) {
        data["early_start"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: max() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) > 0 ? y : x))([...starts]);
      } else {
        console.log("How did this happen?");
      }
    }
    if (((data["early_finish"] ?? null) == null)) {
      data["early_finish"] = util_sequence.getStartOrFinishDate(data["early_start"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "FINISH" });
    } else if (((data["early_start"] ?? null) == null)) {
      data["early_start"] = util_sequence.getStartOrFinishDate(data["early_finish"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "START" });
    }
    return true;
  }

  backwardPass(node: NodeId): boolean {
    let days: any, finish: any, finishes: any, freeFloats: any, start: any, starts: any;
    const successors = Array.from<any>([...this.successors.get(node).keys()]);
    const predecessors = Array.from<any>([...this.predecessors.get(node).keys()]);
    const data = this.nodes.get(node);
    freeFloats = [];
    if ((node === "finish")) {
      data["late_finish"] = data["early_finish"];
    } else {
      finishes = [];
      starts = [];
      for (const successor of successors) {
        const successorData = this.nodes.get(successor);
        const edge = this.successors.get(node).get(successor);
        if ((edge["type"] === "FS")) {
          start = (successorData["late_start"] ?? null);
          if ((start == null)) {
            return null;
          }
          days = 1;
          if (edge["lag_time"]) {
            days += edge["lag_time"];
          }
          if ((days || edge["lag_time"])) {
            finishes.push(temporal.Temporal.PlainDate.from(this.offsetDate(start, (-days), data)).toPlainDateTime(new temporal.Temporal.PlainTime(17)));
            finishes.push(temporal.Temporal.PlainDate.from(this.offsetDate(start, (-days), successorData)).toPlainDateTime(new temporal.Temporal.PlainTime(17)));
          } else {
            finishes.push(start);
          }
          freeFloats.push(this.calculateFreeFloat(data["early_finish"].toPlainDate().add({ days: Math.floor((Math.round((1) * 86400000000 + 0)) / 86400000000) }), successorData["early_start"].toPlainDate(), edge["lag_time"], data, successorData));
        } else if ((edge["type"] === "SS")) {
          start = (successorData["late_start"] ?? null);
          if ((start == null)) {
            return null;
          }
          if (edge["lag_time"]) {
            starts.push(this.offsetDate(start, (-edge["lag_time"]), data));
            starts.push(this.offsetDate(start, (-edge["lag_time"]), successorData));
          } else {
            starts.push(start);
          }
          freeFloats.push(this.calculateFreeFloat(data["early_start"], successorData["early_start"], edge["lag_time"], data, successorData));
        } else if ((edge["type"] === "FF")) {
          finish = (successorData["late_finish"] ?? null);
          if ((finish == null)) {
            return null;
          }
          if (edge["lag_time"]) {
            finishes.push(this.offsetDate(finish, (-edge["lag_time"]), data));
            finishes.push(this.offsetDate(finish, (-edge["lag_time"]), successorData));
          } else {
            finishes.push(finish);
          }
          freeFloats.push(this.calculateFreeFloat(data["early_finish"], successorData["early_finish"], edge["lag_time"], data, successorData));
        } else if ((edge["type"] === "SF")) {
          finish = (successorData["late_finish"] ?? null);
          if ((finish == null)) {
            return null;
          }
          days = ((successorData["duration"] === 0) ? 0 : (-1));
          if (edge["lag_time"]) {
            days += edge["lag_time"];
          }
          if (days) {
            starts.push(temporal.Temporal.PlainDate.from(this.offsetDate(finish, (-days), data)).toPlainDateTime(new temporal.Temporal.PlainTime(9)));
            starts.push(temporal.Temporal.PlainDate.from(this.offsetDate(finish, (-days), successorData)).toPlainDateTime(new temporal.Temporal.PlainTime(9)));
          } else {
            starts.push(finish);
          }
          freeFloats.push(this.calculateFreeFloat(data["early_start"], successorData["early_finish"], edge["lag_time"], data, successorData));
        }
      }
      if ((!(starts.length > 0) ? starts : finishes).length > 0) {
        data["late_start"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: min() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) < 0 ? y : x))([...starts]);
        data["late_finish"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: min() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) < 0 ? y : x))([...finishes]);
        if ((temporal.Temporal.PlainDateTime.compare(this.offsetDate(data["late_start"], data["duration"], data), data["late_finish"]) < 0)) {
          data["late_finish"] = util_sequence.getStartOrFinishDate(data["late_start"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "FINISH" });
        } else {
          data["late_start"] = util_sequence.getStartOrFinishDate(data["late_finish"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "START" });
        }
      } else if (finishes.length > 0) {
        data["late_finish"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: min() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) < 0 ? y : x))([...finishes]);
      } else if (starts.length > 0) {
        data["late_start"] = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: min() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) < 0 ? y : x))([...starts]);
      } else {
        console.log("How did this happen?");
      }
    }
    if (((data["late_finish"] ?? null) == null)) {
      data["late_finish"] = util_sequence.getStartOrFinishDate(data["late_start"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "FINISH" });
    } else if (((data["late_start"] ?? null) == null)) {
      data["late_start"] = util_sequence.getStartOrFinishDate(data["late_finish"], Math.round((data["duration"]) * 86400000000 + 0), data["duration_type"], data["calendar"], { dateType: "START" });
    }
    if ((data["duration_type"] === "WORKTIME")) {
      data["total_float"] = Math.round((util_sequence.countWorkingDays(data["early_finish"], data["late_finish"], data["calendar"])) * 86400000000 + 0);
    } else {
      data["total_float"] = data["early_finish"].until(data["late_finish"], { largestUnit: "days" }).total({ unit: "microseconds" });
      if ((Math.floor((((data["total_float"]) % 86400000000) + 86400000000) % 86400000000 / 1000000) === ((60 * 60) * 8))) {
        data["total_float"] = Math.round(((Math.floor(data["total_float"] / 86400000000) + 1)) * 86400000000 + 0);
      }
    }
    data["free_float"] = (freeFloats.length > 0 ? Math.min(...freeFloats) : null);
    if ((data["free_float"] && (Math.floor((((data["free_float"]) % 86400000000) + 86400000000) % 86400000000 / 1000000) === ((60 * 60) * 8)))) {
      data["free_float"] = Math.round(((Math.floor(data["free_float"] / 86400000000) + 1)) * 86400000000 + 0);
    }
    return true;
  }

  calculateFreeFloat(predecessorDate: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), successorDate: (temporal.Temporal.PlainDate | temporal.Temporal.PlainDateTime), lagTime: number, predecessorData: any, successorData: any): number {
    let minSuccessorDate: any;
    if (!(lagTime)) {
      minSuccessorDate = successorDate;
    } else {
      minSuccessorDate = ((items: any[]) => items.length === 0 ? (() => { throw new Error("ValueError: min() arg is an empty sequence"); })() : items.reduce((x: any, y: any) => (temporal.Temporal.PlainDateTime.compare((y), (x))) < 0 ? y : x))([...[this.offsetDate(successorDate, (-lagTime), predecessorData), this.offsetDate(successorDate, (-lagTime), successorData)]]);
    }
    if ((predecessorData["duration_type"] === "WORKTIME")) {
      return Math.round((util_sequence.countWorkingDays(predecessorDate, minSuccessorDate, predecessorData["calendar"])) * 86400000000 + 0);
    }
    return predecessorDate.until(minSuccessorDate, { largestUnit: "days" }).total({ unit: "microseconds" });
  }

}
