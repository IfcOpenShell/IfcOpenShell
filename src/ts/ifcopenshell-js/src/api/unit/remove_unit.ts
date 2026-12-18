// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/remove_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";
import * as util_unit from "../../util/unit.js";

export function removeUnit(file: ifcopenshell.File, unit: ifcopenshell.EntityInstance): void {
  const unitAssignment = util_unit.getUnitAssignment(file);
  if ((unitAssignment && unitAssignment.Units.includes(unit))) {
    const units = Array.from<any>(unitAssignment.Units);
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(units, units.indexOf(unit));
    if (units.length > 0) {
      unitAssignment.Units = units;
    } else {
      file.remove(unitAssignment);
    }
  }
  util_element.removeDeep2(file, unit);
}
