// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_sequence.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_cascade_schedule from "../../api/sequence/cascade_schedule.js";

export function editSequence(file: ifcopenshell.File, relSequence: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (relSequence[name] = value);
  }
  if (Object.keys(attributes).includes("SequenceType")) {
    api_sequence_cascade_schedule.cascadeSchedule(file, relSequence.RelatedProcess);
  }
}
