// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/assign_sequence.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_sequence_cascade_schedule from "../../api/sequence/cascade_schedule.js";

export function assignSequence(file: ifcopenshell.File, relatingProcess: ifcopenshell.EntityInstance, relatedProcess: ifcopenshell.EntityInstance, options: { sequenceType?: string; } = {}): ifcopenshell.EntityInstance {
  let { sequenceType = "FINISH_START", } = options;
  let rel: any;
  for (rel of (relatedProcess.IsSuccessorFrom ?? [])) {
    if (((rel.RelatingProcess === relatingProcess) && (rel.SequenceType === sequenceType))) {
      return rel;
    }
  }
  rel = file.create("IfcRelSequence", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatingProcess": relatingProcess, "RelatedProcess": relatedProcess, "SequenceType": sequenceType }) });
  api_sequence_cascade_schedule.cascadeSchedule(file, relatingProcess);
  return rel;
}
