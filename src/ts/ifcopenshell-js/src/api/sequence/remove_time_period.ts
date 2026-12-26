// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/remove_time_period.py by src/transpiler.

import * as ifcopenshell from "../../core.js";

export function removeTimePeriod(file: ifcopenshell.File, timePeriod: ifcopenshell.EntityInstance): void {
  file.remove(timePeriod);
}
