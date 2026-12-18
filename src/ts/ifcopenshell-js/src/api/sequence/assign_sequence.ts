// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_sequence.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { createOwnerHistory } from "../../api/owner/create_owner_history.js";
import { cascadeSchedule } from "../../api/sequence/cascade_schedule.js";

export function assignSequence(file: ifcopenshell.File, relatingProcess: ifcopenshell.EntityInstance, relatedProcess: ifcopenshell.EntityInstance, options: { sequenceType?: string; } = {}): ifcopenshell.EntityInstance {
  let { sequenceType = "FINISH_START", } = options;
  let rel: any;
  for (rel of (relatedProcess.IsSuccessorFrom ?? [])) {
    if (((rel.RelatingProcess === relatingProcess) && (rel.SequenceType === sequenceType))) {
      return rel;
    }
  }
  rel = file.create("IfcRelSequence", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": createOwnerHistory(file), "RelatingProcess": relatingProcess, "RelatedProcess": relatedProcess, "SequenceType": sequenceType }) });
  cascadeSchedule(file, relatingProcess);
  return rel;
}
