// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/add_monetary_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addMonetaryUnit(file: ifcopenshell.File, options: { currency?: string; } = {}): ifcopenshell.EntityInstance {
  let { currency = "DOLLARYDOO", } = options;
  return file.create("IfcMonetaryUnit", [currency]);
}
