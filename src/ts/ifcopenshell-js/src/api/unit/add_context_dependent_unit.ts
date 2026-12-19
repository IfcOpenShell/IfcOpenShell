// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/add_context_dependent_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addContextDependentUnit(file: ifcopenshell.File, options: { unitType?: string; name?: string; dimensions?: any; } = {}): ifcopenshell.EntityInstance {
  let { unitType = "USERDEFINED", name = "THINGAMAJIG", dimensions = [0, 0, 0, 0, 0, 0, 0], } = options;
  return file.create("IfcContextDependentUnit", { Dimensions: file.create("IfcDimensionalExponents", [...dimensions]), UnitType: unitType, Name: name });
}
