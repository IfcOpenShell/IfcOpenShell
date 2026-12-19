// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/unassign_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function unassignUnit(file: ifcopenshell.File, options: { units?: Array<ifcopenshell.EntityInstance> | null; } = {}): void {
  let { units = null, } = options;
  const unitAssignments = file.byType("IfcUnitAssignment");
  if (!(unitAssignments.length > 0)) {
    return null;
  }
  const unitAssignment = unitAssignments[0];
  let unitsSet = new Set<any>((unitAssignment.Units ?? []));
  unitsSet = ((other: Set<any>) => new Set<any>([...unitsSet].filter((v: any) => !other.has(v))))(new Set<any>(new Set<any>((units ?? []))));
  if ((unitsSet?.size ?? 0) > 0) {
    unitAssignment.Units = Array.from<any>(unitsSet);
    return null;
  }
  file.remove(unitAssignment);
}
