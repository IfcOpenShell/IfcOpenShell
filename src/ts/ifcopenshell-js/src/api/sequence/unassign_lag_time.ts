// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/unassign_lag_time.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_sequence_cascade_schedule from "../../api/sequence/cascade_schedule.js";

export function unassignLagTime(file: ifcopenshell.File, relSequence: ifcopenshell.EntityInstance): void {
  let currentLagTime: any;
  if ((file.getTotalInverses((currentLagTime = relSequence.TimeLag)) === 1)) {
    file.remove(currentLagTime);
  } else {
    relSequence.TimeLag = null;
  }
  api_sequence_cascade_schedule.cascadeSchedule(file, relSequence.RelatedProcess);
}
