// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/unassign_sequence.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { cascadeSchedule } from "../../api/sequence/cascade_schedule.js";
import { removeDeep2 } from "../../util/element.js";

export function unassignSequence(file: ifcopenshell.File, relatingProcess: ifcopenshell.EntityInstance, relatedProcess: ifcopenshell.EntityInstance, options: { sequenceType?: string; } = {}): void {
  let { sequenceType = null, } = options;
  for (const rel of (relatedProcess.IsSuccessorFrom ?? [])) {
    if ((rel.RelatingProcess !== relatingProcess)) {
      continue;
    }
    if (((sequenceType != null) && (rel.SequenceType !== sequenceType))) {
      continue;
    }
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      removeDeep2(file, history);
    }
  }
  cascadeSchedule(file, relatedProcess);
}
