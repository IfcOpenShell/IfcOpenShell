// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/add_conversion_based_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { imperialTypes, namedDimensions, siConversions, siOffsets, siTypeNames } from "../../util/unit.js";

export function addConversionBasedUnit(file: ifcopenshell.File, options: { name?: string; conversionOffset?: number | null; } = {}): ifcopenshell.EntityInstance {
  let { name = "foot", conversionOffset = null, } = options;
  let siUnit: any;
  const unitType = ((d: any, k: any) => (k in Object(d) ? d[k] : "USERDEFINED"))(imperialTypes, name);
  const dimensions = namedDimensions[unitType];
  const exponents = file.create("IfcDimensionalExponents", [...dimensions]);
  const siName = siTypeNames[unitType];
  if ((unitType === "MASSUNIT")) {
    siUnit = file.create("IfcSIUnit", { UnitType: unitType, Name: siName, Prefix: "KILO" });
  } else {
    siUnit = file.create("IfcSIUnit", { UnitType: unitType, Name: siName });
  }
  const conversionReal = ((d: any, k: any) => (k in Object(d) ? d[k] : 1))(siConversions, name);
  const valueComponent = file.create("IfcReal", { ...({ "wrappedValue": conversionReal }) });
  const conversionFactor = file.create("IfcMeasureWithUnit", [valueComponent, siUnit]);
  if (!(conversionOffset)) {
    conversionOffset = ((d: any, k: any) => (k in Object(d) ? d[k] : 0))(siOffsets, name);
  }
  if (conversionOffset) {
    return file.create("IfcConversionBasedUnitWithOffset", [exponents, unitType, name, conversionFactor, conversionOffset]);
  }
  return file.create("IfcConversionBasedUnit", [exponents, unitType, name, conversionFactor]);
}
