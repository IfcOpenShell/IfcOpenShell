// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/add_derived_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addDerivedUnit(file: ifcopenshell.File, unitType: string, userdefinedtype: string, attributes: Map<ifcopenshell.EntityInstance, number>): ifcopenshell.EntityInstance {
  const deriveUnitElements = [];
  for (const namedUnit of [...attributes.keys()]) {
    deriveUnitElements.push(file.create("IfcDerivedUnitElement", { Unit: namedUnit, Exponent: attributes.get(namedUnit) }));
  }
  return file.create("IfcDerivedUnit", { Elements: deriveUnitElements, UnitType: unitType, UserDefinedType: userdefinedtype });
}
