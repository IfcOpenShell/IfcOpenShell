// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/add_si_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_unit from "../../util/unit.js";

export function addSiUnit(file: ifcopenshell.File, options: { unitType?: string; prefix?: string; } = {}): ifcopenshell.EntityInstance {
  let { unitType = "LENGTHUNIT", prefix = null, } = options;
  const name = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(util_unit.siTypeNames, unitType);
  return file.create("IfcSIUnit", { UnitType: unitType, Name: name, Prefix: prefix });
}
