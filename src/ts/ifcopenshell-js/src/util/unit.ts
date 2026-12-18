// Transpiled from src/ifcopenshell-python/ifcopenshell/util/unit.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as api_georeference_edit_georeferencing from "../api/georeference/edit_georeferencing.js";
import * as api_unit_add_conversion_based_unit from "../api/unit/add_conversion_based_unit.js";
import * as api_unit_add_si_unit from "../api/unit/add_si_unit.js";
import * as api_unit_assign_unit from "../api/unit/assign_unit.js";
import * as util_element from "../util/element.js";
import * as util_geolocation from "../util/geolocation.js";

export type DimensionalExponents = [number, number, number, number, number, number, number];

export const prefixes: any = ({ "EXA": 1e+18, "PETA": 1000000000000000.0, "TERA": 1000000000000.0, "GIGA": 1000000000.0, "MEGA": 1000000.0, "KILO": 1000.0, "HECTO": 100.0, "DECA": 10.0, "DECI": 0.1, "CENTI": 0.01, "MILLI": 0.001, "MICRO": 1e-06, "NANO": 1e-09, "PICO": 1e-12, "FEMTO": 1e-15, "ATTO": 1e-18 });

export const unitNames: any = ["AMPERE", "BECQUEREL", "CANDELA", "COULOMB", "CUBIC_METRE", "DEGREE_CELSIUS", "FARAD", "GRAM", "GRAY", "HENRY", "HERTZ", "JOULE", "KELVIN", "LUMEN", "LUX", "MOLE", "NEWTON", "OHM", "PASCAL", "RADIAN", "SECOND", "SIEMENS", "SIEVERT", "SQUARE_METRE", "METRE", "STERADIAN", "TESLA", "VOLT", "WATT", "WEBER"];

export const siDimensions: { [key: string]: DimensionalExponents } = ({ "METRE": [1, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "SQUARE_METRE": [2, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "CUBIC_METRE": [3, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "GRAM": [0, 1, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "SECOND": [0, 0, 1, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "AMPERE": [0, 0, 0, 1, 0, 0, 0] as [number, number, number, number, number, number, number], "KELVIN": [0, 0, 0, 0, 1, 0, 0] as [number, number, number, number, number, number, number], "MOLE": [0, 0, 0, 0, 0, 1, 0] as [number, number, number, number, number, number, number], "CANDELA": [0, 0, 0, 0, 0, 0, 1] as [number, number, number, number, number, number, number], "RADIAN": [0, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "STERADIAN": [0, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "HERTZ": [0, 0, (-1), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "NEWTON": [1, 1, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "PASCAL": [(-1), 1, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "JOULE": [2, 1, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "WATT": [2, 1, (-3), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "COULOMB": [0, 0, 1, 1, 0, 0, 0] as [number, number, number, number, number, number, number], "VOLT": [2, 1, (-3), (-1), 0, 0, 0] as [number, number, number, number, number, number, number], "FARAD": [(-2), (-1), 4, 2, 0, 0, 0] as [number, number, number, number, number, number, number], "OHM": [2, 1, (-3), (-2), 0, 0, 0] as [number, number, number, number, number, number, number], "SIEMENS": [(-2), (-1), 3, 2, 0, 0, 0] as [number, number, number, number, number, number, number], "WEBER": [2, 1, (-2), (-1), 0, 0, 0] as [number, number, number, number, number, number, number], "TESLA": [0, 1, (-2), (-1), 0, 0, 0] as [number, number, number, number, number, number, number], "HENRY": [2, 1, (-2), (-2), 0, 0, 0] as [number, number, number, number, number, number, number], "DEGREE_CELSIUS": [0, 0, 0, 0, 1, 0, 0] as [number, number, number, number, number, number, number], "LUMEN": [0, 0, 0, 0, 0, 0, 1] as [number, number, number, number, number, number, number], "LUX": [(-2), 0, 0, 0, 0, 0, 1] as [number, number, number, number, number, number, number], "BECQUEREL": [0, 0, (-1), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "GRAY": [2, 0, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "SIEVERT": [2, 0, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "OTHERWISE": [0, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number] });

export const siTypeNames: any = ({ "ABSORBEDDOSEUNIT": "GRAY", "AMOUNTOFSUBSTANCEUNIT": "MOLE", "AREAUNIT": "SQUARE_METRE", "DOSEEQUIVALENTUNIT": "SIEVERT", "ELECTRICCAPACITANCEUNIT": "FARAD", "ELECTRICCHARGEUNIT": "COULOMB", "ELECTRICCONDUCTANCEUNIT": "SIEMENS", "ELECTRICCURRENTUNIT": "AMPERE", "ELECTRICRESISTANCEUNIT": "OHM", "ELECTRICVOLTAGEUNIT": "VOLT", "ENERGYUNIT": "JOULE", "FORCEUNIT": "NEWTON", "FREQUENCYUNIT": "HERTZ", "ILLUMINANCEUNIT": "LUX", "INDUCTANCEUNIT": "HENRY", "LENGTHUNIT": "METRE", "LUMINOUSFLUXUNIT": "LUMEN", "LUMINOUSINTENSITYUNIT": "CANDELA", "MAGNETICFLUXDENSITYUNIT": "TESLA", "MAGNETICFLUXUNIT": "WEBER", "MASSUNIT": "GRAM", "PLANEANGLEUNIT": "RADIAN", "POWERUNIT": "WATT", "PRESSUREUNIT": "PASCAL", "RADIOACTIVITYUNIT": "BECQUEREL", "SOLIDANGLEUNIT": "STERADIAN", "THERMODYNAMICTEMPERATUREUNIT": "KELVIN", "TIMEUNIT": "SECOND", "VOLUMEUNIT": "CUBIC_METRE", "USERDEFINED": "METRE" });

export const namedDimensions: { [key: string]: DimensionalExponents } = ({ "ABSORBEDDOSEUNIT": [2, 0, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "AMOUNTOFSUBSTANCEUNIT": [0, 0, 0, 0, 0, 1, 0] as [number, number, number, number, number, number, number], "AREAUNIT": [2, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "DOSEEQUIVALENTUNIT": [2, 0, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "ELECTRICCAPACITANCEUNIT": [(-2), (-1), 4, 2, 0, 0, 0] as [number, number, number, number, number, number, number], "ELECTRICCHARGEUNIT": [0, 0, 1, 1, 0, 0, 0] as [number, number, number, number, number, number, number], "ELECTRICCONDUCTANCEUNIT": [(-2), (-1), 3, 2, 0, 0, 0] as [number, number, number, number, number, number, number], "ELECTRICCURRENTUNIT": [0, 0, 0, 1, 0, 0, 0] as [number, number, number, number, number, number, number], "ELECTRICRESISTANCEUNIT": [2, 1, (-3), (-2), 0, 0, 0] as [number, number, number, number, number, number, number], "ELECTRICVOLTAGEUNIT": [2, 1, (-3), (-1), 0, 0, 0] as [number, number, number, number, number, number, number], "ENERGYUNIT": [2, 1, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "FORCEUNIT": [1, 1, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "FREQUENCYUNIT": [0, 0, (-1), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "ILLUMINANCEUNIT": [(-2), 0, 0, 0, 0, 1, 1] as [number, number, number, number, number, number, number], "INDUCTANCEUNIT": [2, 1, (-2), (-2), 0, 0, 0] as [number, number, number, number, number, number, number], "LENGTHUNIT": [1, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "LUMINOUSFLUXUNIT": [0, 0, 0, 0, 0, 1, 1] as [number, number, number, number, number, number, number], "LUMINOUSINTENSITYUNIT": [0, 0, 0, 0, 0, 0, 1] as [number, number, number, number, number, number, number], "MAGNETICFLUXDENSITYUNIT": [0, 1, (-2), (-1), 0, 0, 0] as [number, number, number, number, number, number, number], "MAGNETICFLUXUNIT": [2, 1, (-2), (-1), 0, 0, 0] as [number, number, number, number, number, number, number], "MASSUNIT": [0, 1, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "PLANEANGLEUNIT": [0, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "POWERUNIT": [2, 1, (-3), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "PRESSUREUNIT": [(-1), 1, (-2), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "RADIOACTIVITYUNIT": [0, 0, (-1), 0, 0, 0, 0] as [number, number, number, number, number, number, number], "SOLIDANGLEUNIT": [0, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "THERMODYNAMICTEMPERATUREUNIT": [0, 0, 0, 0, 1, 0, 0] as [number, number, number, number, number, number, number], "TIMEUNIT": [0, 0, 1, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "VOLUMEUNIT": [3, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number], "USERDEFINED": [0, 0, 0, 0, 0, 0, 0] as [number, number, number, number, number, number, number] });

export const siConversions: any = ({ "thou": 2.54e-05, "inch": 0.0254, "foot": 0.3048, "yard": 0.914, "mile": 1609, "square thou": 6.4516e-10, "square inch": 0.0006452, "square foot": 0.09290304, "square yard": 0.83612736, "acre": 4046.86, "square mile": 2588881, "cubic thou": 1.6387064e-14, "cubic inch": 1.639e-05, "cubic foot": 0.02831684671168849, "cubic yard": 0.7636, "cubic mile": 4165509529, "litre": 0.001, "fluid ounce UK": 2.84130625e-05, "fluid ounce US": 2.957353e-05, "pint UK": 0.000568, "pint US": 0.000473, "gallon UK": 0.004546, "gallon US": 0.003785, "degree": (Math.PI / 180), "ounce": 0.02835, "pound": 0.454, "ton UK": 1016.0469088, "ton US": 907.18474, "tonne": 1000.0, "lbf": 4.4482216153, "kip": 4448.2216153, "psi": 6894.7572932, "ksi": 6894757.2932, "psf": 47.88025898, "ksf": 47880.25898, "minute": 60, "hour": 3600, "day": 86400, "btu": 1055.056, "fahrenheit": 1.8 });

export const siOffsets: any = ({ "fahrenheit": (-459.67) });

export const imperialTypes: any = ({ "thou": "LENGTHUNIT", "inch": "LENGTHUNIT", "foot": "LENGTHUNIT", "yard": "LENGTHUNIT", "mile": "LENGTHUNIT", "square thou": "AREAUNIT", "square inch": "AREAUNIT", "square foot": "AREAUNIT", "square yard": "AREAUNIT", "acre": "AREAUNIT", "square mile": "AREAUNIT", "cubic thou": "VOLUMEUNIT", "cubic inch": "VOLUMEUNIT", "cubic foot": "VOLUMEUNIT", "cubic yard": "VOLUMEUNIT", "cubic mile": "VOLUMEUNIT", "litre": "VOLUMEUNIT", "fluid ounce UK": "VOLUMEUNIT", "fluid ounce US": "VOLUMEUNIT", "pint UK": "VOLUMEUNIT", "pint US": "VOLUMEUNIT", "gallon UK": "VOLUMEUNIT", "gallon US": "VOLUMEUNIT", "degree": "PLANEANGLEUNIT", "ounce": "MASSUNIT", "pound": "MASSUNIT", "ton UK": "MASSUNIT", "ton US": "MASSUNIT", "tonne": "MASSUNIT", "lbf": "FORCEUNIT", "kip": "FORCEUNIT", "psi": "PRESSUREUNIT", "ksi": "PRESSUREUNIT", "psf": "PRESSUREUNIT", "ksf": "PRESSUREUNIT", "minute": "TIMEUNIT", "hour": "TIMEUNIT", "day": "TIMEUNIT", "btu": "ENERGYUNIT", "fahrenheit": "THERMODYNAMICTEMPERATUREUNIT" });

export const prefixSymbols: any = ({ "EXA": "E", "PETA": "P", "TERA": "T", "GIGA": "G", "MEGA": "M", "KILO": "k", "HECTO": "h", "DECA": "da", "DECI": "d", "CENTI": "c", "MILLI": "m", "MICRO": "\u03bc", "NANO": "n", "PICO": "p", "FEMTO": "f", "ATTO": "a" });

export const unitSymbols: any = ({ "CUBIC_METRE": "m3", "GRAM": "g", "SECOND": "s", "SQUARE_METRE": "m2", "METRE": "m", "NEWTON": "N", "PASCAL": "Pa", "RADIAN": "rad", "AMPERE": "A", "BECQUEREL": "Bq", "CANDELA": "cd", "COULOMB": "C", "DEGREE_CELSIUS": "\u00b0C", "FARAD": "F", "GRAY": "Gy", "HENRY": "H", "HERTZ": "Hz", "JOULE": "J", "KELVIN": "K", "LUMEN": "lm", "LUX": "lx", "MOLE": "mol", "OHM": "\u03a9", "SIEMENS": "S", "SIEVERT": "Sv", "STERADIAN": "sr", "TESLA": "T", "VOLT": "V", "WATT": "W", "WEBER": "Wb", "pound-force": "lbf", "pound-force per square inch": "psi", "thou": "th", "inch": "in", "foot": "ft", "yard": "yd", "mile": "mi", "square thou": "th2", "square inch": "in2", "square foot": "ft2", "square yard": "yd2", "acre": "ac", "square mile": "mi2", "cubic thou": "th3", "cubic inch": "in3", "cubic foot": "ft3", "cubic yard": "yd3", "cubic mile": "mi3", "litre": "L", "fluid ounce UK": "fl oz", "fluid ounce US": "fl oz", "pint UK": "pt", "pint US": "pt", "gallon UK": "gal", "gallon US": "gal", "degree": "\u00b0", "ounce": "oz", "pound": "lb", "ton UK": "ton", "ton US": "ton", "tonne": "t", "lbf": "lbf", "kip": "kip", "psi": "psi", "ksi": "ksi", "psf": "psf", "ksf": "ksf", "minute": "min", "hour": "hr", "day": "day", "btu": "btu", "fahrenheit": "\u00b0F" });

export type QUANTITY_CLASS = "IfcQuantityCount" | "IfcQuantityNumber" | "IfcQuantityLength" | "IfcQuantityArea" | "IfcQuantityVolume" | "IfcQuantityWeight" | "IfcQuantityTime" | "IfcQuantityCount";

export type MEASURE_CLASS = "IfcNumericMeasure" | "IfcLengthMeasure" | "IfcAreaMeasure" | "IfcVolumeMeasure" | "IfcMassMeasure";

export function getPrefix(text: any): any {
  if (text) {
    for (const prefix of Object.keys(prefixes)) {
      if (text.toUpperCase().includes(prefix)) {
        return prefix;
      }
    }
  }
  return null;
}

export function getPrefixMultiplier(text: any): any {
  if (!(text)) {
    return 1;
  }
  const prefix = getPrefix(text);
  if (prefix) {
    return prefixes[prefix];
  }
  return 1;
}

export function getUnitName(text: string): string | null {
  text = text.toUpperCase().replaceAll("METER", "METRE");
  for (const name of unitNames) {
    if (text.includes(name.replaceAll("_", " "))) {
      return name;
    }
  }
  return null;
}

export function getUnitNameUniversal(text: string): string | null {
  let name: any;
  text = text.toUpperCase().replaceAll("METER", "METRE");
  for (name of unitNames) {
    if (text.includes(name.replaceAll("_", " "))) {
      return name;
    }
  }
  for (name of Object.keys(imperialTypes)) {
    if (text.includes(name.toUpperCase())) {
      return name;
    }
  }
  return null;
}

export function getFullUnitName(unit: ifcopenshell.EntityInstance): string {
  const prefix = (("Prefix" in Object(unit) ? unit["Prefix"] : null) || "");
  return (prefix + unit.Name.toUpperCase());
}

export function getSiDimensions(name: string): DimensionalExponents {
  return ((d: any, k: any) => (k in Object(d) ? d[k] : siDimensions["OTHERWISE"]))(siDimensions, name);
}

export function getNamedDimensions(name: string): DimensionalExponents {
  return ((d: any, k: any) => (k in Object(d) ? d[k] : [0, 0, 0, 0, 0, 0, 0]))(namedDimensions, name);
}

export function getUnitDimensions(unit: ifcopenshell.EntityInstance): DimensionalExponents {
  let i: any;
  if (unit.isA("IfcDerivedUnit")) {
    const dimensions = [0, 0, 0, 0, 0, 0, 0];
    for (const element of unit.Elements) {
      const elementDimensions = getUnitDimensions(element.Unit);
      for (i = 0; i < 7; i++) {
        dimensions[i] += (elementDimensions[i] * element.Exponent);
      }
    }
    return (Array.from<any>(dimensions) as any) as DimensionalExponents;
  }
  if (unit.isA("IfcSIUnit")) {
    return getSiDimensions(unit.Name.replaceAll("METER", "METRE"));
  }
  return getNamedDimensions(("UnitType" in Object(unit) ? unit["UnitType"] : null));
}

export function identifyUnitDimensions(unit: ifcopenshell.EntityInstance): string | null {
  const dimensions = getUnitDimensions(unit);
  for (const [name, named] of Object.entries<any>(namedDimensions)) {
    if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(named, dimensions)) {
      return name;
    }
  }
  return null;
}

export function getUnitAssignment(ifcFile: ifcopenshell.File): ifcopenshell.EntityInstance | null {
  return ifcFile.byType("IfcProject")[0].UnitsInContext;
}

export function cacheUnits(ifcFile: ifcopenshell.File): void {
  let assignment: any;
  ifcFile.units = ({  });
  if ((assignment = getUnitAssignment(ifcFile))) {
    const allUnits = (assignment.Units ?? []);
    const units = Object.fromEntries(Array.from<any>(allUnits).filter((u: any) => ("UnitType" in Object(u) ? u["UnitType"] : null)).map((u: any) => [u.UnitType, u]));
    for (const unit of allUnits) {
      if (unit.isA("IfcDerivedUnit")) {
        const dimension = identifyUnitDimensions(unit);
        if ((dimension && !Object.hasOwn(units as object, dimension))) {
          units[dimension] = unit;
        }
      }
    }
    ifcFile.units = units;
  }
}

export function clearUnitCache(ifcFile: ifcopenshell.File): void {
  ifcFile.units = ({  });
}

export function getProjectUnit(ifcFile: ifcopenshell.File, unitType: string, options: { useCache?: boolean; } = {}): ifcopenshell.EntityInstance | null {
  let { useCache = false, } = options;
  let unitAssignment: any, units: any;
  if ((useCache && !(Object.keys((ifcFile.units ?? {})).length > 0))) {
    cacheUnits(ifcFile);
  }
  if (Object.keys((units = (ifcFile.units ?? {})) ?? {}).length > 0) {
    return ((d: any, k: any) => (k in Object(d) ? d[k] : null))(units, unitType);
  }
  if ((unitAssignment = getUnitAssignment(ifcFile))) {
    let dimensionalMatch = null;
    for (const unit of (unitAssignment.Units ?? [])) {
      if ((("UnitType" in Object(unit) ? unit["UnitType"] : null) === unitType)) {
        return unit;
      }
      if (((dimensionalMatch == null) && unit.isA("IfcDerivedUnit") && (identifyUnitDimensions(unit) === unitType))) {
        dimensionalMatch = unit;
      }
    }
    return dimensionalMatch;
  }
  return null;
}

export function getCandidateUnits(ifcFile: ifcopenshell.File, unitType: string): Array<ifcopenshell.EntityInstance> {
  const candidates = ifcFile.byType("IfcNamedUnit").filter((u: any) => (("UnitType" in Object(u) ? u["UnitType"] : null) === unitType));
  for (const unit of ifcFile.byType("IfcDerivedUnit")) {
    if (((("UnitType" in Object(unit) ? unit["UnitType"] : null) === unitType) || (identifyUnitDimensions(unit) === unitType))) {
      candidates.push(unit);
    }
  }
  return candidates;
}

export function getPropertyUnit(prop: ifcopenshell.EntityInstance, ifcFile: ifcopenshell.File | null, options: { useCache?: boolean; } = {}): ifcopenshell.EntityInstance | null {
  let { useCache = false, } = options;
  let measureClass: any, unit: any, unitType: any;
  if ((unit = ("Unit" in Object(prop) ? prop["Unit"] : null))) {
    return unit;
  }
  let value = null;
  measureClass = null;
  if (prop.isA("IfcPhysicalSimpleQuantity")) {
    const entity: any = prop.declaration();
    measureClass = entity.asEntity().attributeByIndex(3).typeOfAttribute().asNamedType().declaredType().name();
  } else if (prop.isA("IfcPropertySingleValue")) {
    if ((value = prop.NominalValue)) {
      measureClass = value.isA();
    }
  } else if (prop.isA("IfcPropertyEnumeratedValue")) {
    if (prop.EnumerationReference) {
      if ((unit = prop.EnumerationReference.Unit)) {
        return unit;
      }
      if ((value = ((r: IteratorResult<any>) => (r.done ? null : r.value))((prop.EnumerationReference.EnumerationValues ?? [])[Symbol.iterator]().next()))) {
        measureClass = value.isA();
      }
    }
    if ((value = ((r: IteratorResult<any>) => (r.done ? null : r.value))((prop.EnumerationValues ?? [])[Symbol.iterator]().next()))) {
      measureClass = value.isA();
    }
  } else if (prop.isA("IfcPropertyListValue")) {
    if ((value = ((r: IteratorResult<any>) => (r.done ? null : r.value))((prop.ListValues ?? [])[Symbol.iterator]().next()))) {
      measureClass = value.isA();
    }
  } else if (prop.isA("IfcPropertyBoundedValue")) {
    if ((value = (prop.UpperBoundValue || prop.LowerBoundValue || prop.SetPointValue))) {
      measureClass = value.isA();
    }
  }
  if ((measureClass && (unitType = getMeasureUnitType(measureClass)))) {
    if (!(ifcFile)) {
      ifcFile = prop.file();
    }
    return getProjectUnit(ifcFile, unitType, { useCache });
  }
  return null;
}

export function getPropertyTableUnit(prop: ifcopenshell.EntityInstance, ifcFile: ifcopenshell.File | null, options: { useCache?: boolean; } = {}): { [key: string]: ifcopenshell.EntityInstance | null } {
  let { useCache = false, } = options;
  let unit: any, unitType: any, value: any;
  if (!(ifcFile)) {
    ifcFile = prop.file();
  }
  let definingUnit = null;
  if ((unit = prop.DefiningUnit)) {
    definingUnit = unit;
  } else if ((value = ((r: IteratorResult<any>) => (r.done ? null : r.value))((prop.DefiningValues ?? [])[Symbol.iterator]().next()))) {
    if ((unitType = getMeasureUnitType(value.isA()))) {
      definingUnit = getProjectUnit(ifcFile, unitType, { useCache });
    }
  }
  let definedUnit = null;
  if ((unit = prop.DefinedUnit)) {
    definedUnit = unit;
  } else if ((value = ((r: IteratorResult<any>) => (r.done ? null : r.value))((prop.DefinedValues ?? [])[Symbol.iterator]().next()))) {
    if ((unitType = getMeasureUnitType(value.isA()))) {
      definedUnit = getProjectUnit(ifcFile, unitType, { useCache });
    }
  }
  return ({ "DefiningUnit": definingUnit, "DefinedUnit": definedUnit });
}

export function getUnitMeasureClass(unitType: string): MEASURE_CLASS {
  if ((unitType === "USERDEFINED")) {
    return "IfcNumericMeasure";
  }
  return (("Ifc" + ((s: string) => s.charAt(0).toUpperCase() + s.slice(1).toLowerCase())(unitType.slice(0, (-4)).toLowerCase())) + "Measure") as MEASURE_CLASS;
}

export function getMeasureUnitType(measureClass: string): string {
  if ((measureClass === "IfcNumericMeasure")) {
    return "USERDEFINED";
  }
  for (const text of ["Ifc", "Measure", "Non", "Positive", "Negative"]) {
    measureClass = measureClass.replaceAll(text, "");
  }
  return (measureClass.toUpperCase() + "UNIT");
}

export function getSymbolMeasureClass(options: { symbol?: string; } = {}): MEASURE_CLASS {
  let { symbol = null, } = options;
  if (!(symbol)) {
    return "IfcNumericMeasure";
  }
  symbol = symbol.toLowerCase();
  if (["km", "m", "cm", "mm", "ly", "lf", "lin", "yd", "ft", "in"].includes(symbol as any)) {
    return "IfcLengthMeasure";
  } else if (["km2", "m2", "cm2", "mm2", "sqy", "sqft", "sqin"].includes(symbol as any)) {
    return "IfcAreaMeasure";
  } else if (["km3", "m3", "cm3", "mm3", "cy", "cft", "cin"].includes(symbol as any)) {
    return "IfcVolumeMeasure";
  } else if (["kg", "g", "mt", "kt", "t"].includes(symbol as any)) {
    return "IfcMassMeasure";
  } else if (["day", "d", "hour", "hr", "h", "minute", "min", "m", "second", "sec", "s"].includes(symbol as any)) {
    return "IfcTimeMeasure" as MEASURE_CLASS;
  }
  return "IfcNumericMeasure";
}

export function getSymbolQuantityClass(options: { symbol?: string; } = {}): QUANTITY_CLASS {
  let { symbol = null, } = options;
  if (!(symbol)) {
    return "IfcQuantityCount";
  }
  symbol = symbol.toLowerCase();
  if (["km", "m", "cm", "mm", "ly", "lf", "lin", "yd", "ft", "in"].includes(symbol as any)) {
    return "IfcQuantityLength";
  } else if (["km2", "m2", "cm2", "mm2", "sqy", "sqft", "sqin"].includes(symbol as any)) {
    return "IfcQuantityArea";
  } else if (["km3", "m3", "cm3", "mm3", "cy", "cft", "cin"].includes(symbol as any)) {
    return "IfcQuantityVolume";
  } else if (["kg", "g", "mt", "kt", "t"].includes(symbol as any)) {
    return "IfcQuantityWeight";
  } else if (["day", "d", "hour", "hr", "h", "minute", "min", "m", "second", "sec", "s"].includes(symbol as any)) {
    return "IfcQuantityTime";
  }
  return "IfcQuantityCount";
}

export function getUnitSymbol(unit: ifcopenshell.EntityInstance): string {
  let symbol: any;
  if (unit.isA("IfcDerivedUnit")) {
    return getDerivedUnitSymbol(unit);
  }
  symbol = "";
  if (unit.isA("IfcSIUnit")) {
    symbol += ((d: any, k: any) => (k in Object(d) ? d[k] : ""))(prefixSymbols, unit.Prefix);
  }
  symbol += ((d: any, k: any) => (k in Object(d) ? d[k] : "?"))(unitSymbols, unit.Name.replaceAll("METER", "METRE"));
  if ((unit.isA("IfcContextDependentUnit") && (unit.UnitType === "USERDEFINED"))) {
    symbol = unit.Name;
  }
  return symbol;
}

export function getDerivedUnitSymbol(unit: ifcopenshell.EntityInstance): string {
  const numerator = [];
  const denominator = [];
  for (const element of unit.Elements) {
    let symbol = getUnitSymbol(element.Unit);
    const exponent = Math.abs(element.Exponent);
    if ((exponent !== 1)) {
      symbol += String(exponent);
    }
    ((element.Exponent > 0) ? numerator : denominator).push(symbol);
  }
  let result = (numerator.join(".") || "1");
  if (denominator.length > 0) {
    result += ("/" + denominator.join("."));
  }
  return result;
}

export function convertUnit(value: number, fromUnit: ifcopenshell.EntityInstance, toUnit: ifcopenshell.EntityInstance): number {
  return convert(value, ("Prefix" in Object(fromUnit) ? fromUnit["Prefix"] : null), fromUnit.Name, ("Prefix" in Object(toUnit) ? toUnit["Prefix"] : null), toUnit.Name);
}

export function mmToM(value: number): number {
  return (value / 1000);
}

export function convert(value: number, fromPrefix: string, fromUnit: string, toPrefix: string, toUnit: string): number {
  if (Object.hasOwn(siConversions as object, fromUnit.toLowerCase())) {
    value *= siConversions[fromUnit.toLowerCase()];
  } else if (fromPrefix) {
    value *= getPrefixMultiplier(fromPrefix);
    if (fromUnit.includes("SQUARE")) {
      value *= getPrefixMultiplier(fromPrefix);
    } else if (fromUnit.includes("CUBIC")) {
      value *= getPrefixMultiplier(fromPrefix);
      value *= getPrefixMultiplier(fromPrefix);
    }
  }
  if (Object.hasOwn(siConversions as object, toUnit.toLowerCase())) {
    return (value * (1 / siConversions[toUnit.toLowerCase()]));
  } else if (toPrefix) {
    value *= (1 / getPrefixMultiplier(toPrefix));
    if (fromUnit.includes("SQUARE")) {
      value *= (1 / getPrefixMultiplier(toPrefix));
    } else if (fromUnit.includes("CUBIC")) {
      value *= (1 / getPrefixMultiplier(toPrefix));
      value *= (1 / getPrefixMultiplier(toPrefix));
    }
  }
  return value;
}

export function getNamedUnitScale(unit: ifcopenshell.EntityInstance): number {
  let lengthExponent: any, otherExponents: any;
  let scale = 1.0;
  while (unit.isA("IfcConversionBasedUnit")) {
    const conversionFactor = unit.ConversionFactor;
    scale *= conversionFactor.ValueComponent.wrappedValue;
    unit = conversionFactor.UnitComponent;
  }
  if (unit.isA("IfcSIUnit")) {
    let prefixMultiplier = getPrefixMultiplier(unit.Prefix);
    [lengthExponent, ...otherExponents] = getSiDimensions(unit.Name.replaceAll("METER", "METRE"));
    if (((lengthExponent > 0) && !(otherExponents.some(Boolean)))) {
      prefixMultiplier **= lengthExponent;
    }
    scale *= prefixMultiplier;
  }
  return scale;
}

export function getDerivedUnitScale(unit: ifcopenshell.EntityInstance): number {
  let scale = 1.0;
  for (const element of unit.Elements) {
    scale *= (getNamedUnitScale(element.Unit) ** element.Exponent);
  }
  return scale;
}

export function getUnitScale(unit: ifcopenshell.EntityInstance): number {
  if (unit.isA("IfcDerivedUnit")) {
    return getDerivedUnitScale(unit);
  }
  return getNamedUnitScale(unit);
}

export function calculateUnitScale(ifcFile: ifcopenshell.File, options: { unitType?: string; } = {}): number {
  let { unitType = "LENGTHUNIT", } = options;
  let projects: any, unit: any, units: any;
  if (((ifcFile instanceof ifcopenshell.File) && unitType)) {
    const schema: any = ifcopenshell.schemaByName(ifcFile.schemaIdentifier());
    let validTypes: any = new Set<any>(schema.declarationByName("IfcUnitEnum").asEnumerationType().enumerationItems());
    Array.from<any>(new Set<any>(schema.declarationByName("IfcDerivedUnitEnum").asEnumerationType().enumerationItems())).forEach((v: any) => validTypes.add(v));
    if (!validTypes.has(unitType)) {
      throw new Error(`Unit type ${JSON.stringify(unitType)} does not name a valid type`);
    }
  }
  if ((!((projects = ifcFile.byType("IfcProject")).length > 0) || !((units = projects[0].UnitsInContext)))) {
    return 1;
  }
  let unitScale = 1;
  for (unit of units.Units) {
    if ((("UnitType" in Object(unit) ? unit["UnitType"] : undefined) !== unitType)) {
      continue;
    }
    unitScale *= getUnitScale(unit);
  }
  return unitScale;
}

export function formatLength(value: number, precision: number, options: { decimalPlaces?: number; suppressZeroInches?: any; unitSystem?: string; inputUnit?: string; outputUnit?: string; } = {}): string {
  let { decimalPlaces = 2, suppressZeroInches = true, unitSystem = "imperial", inputUnit = "foot", outputUnit = "foot", } = options;
  let denominator: any, feet: any, inches: any, numerator: any;
  if ((unitSystem === "imperial")) {
    if ((inputUnit === "foot")) {
      feet = Math.trunc(Number(value));
      inches = ((value - feet) * 12);
    } else if ((inputUnit === "inch")) {
      inches = (value % 12);
      feet = Math.trunc(Number(Math.round(((value - inches) / 12))));
    }
    const nearest = Math.round((inches * precision));
    const divisor = ((a: number, b: number): number => { while (b) [a, b] = [b, a % b]; return Math.abs(a); })(nearest, Math.trunc(Number(precision)));
    numerator = Math.floor(nearest / divisor);
    denominator = Math.floor(Math.trunc(Number(precision)) / divisor);
    if ((denominator === 1)) {
      if ((suppressZeroInches && (numerator === 0))) {
        if ((outputUnit === "foot")) {
          return `${feet}'`;
        }
        return `${(feet * 12)}"`;
      }
      if ((outputUnit === "foot")) {
        return `${feet}' - ${numerator}"`;
      }
      return `${((feet * 12) + numerator)}"`;
    }
    if ((numerator > denominator)) {
      const remainder = (numerator % denominator);
      const whole = Math.trunc(Number(((numerator - remainder) / denominator)));
      if ((outputUnit === "foot")) {
        return `${feet}' - ${whole} ${remainder}/${denominator}"`;
      }
      return `${((feet * 12) + whole)} ${remainder}/${denominator}"`;
    }
    if ((outputUnit === "foot")) {
      return `${feet}' - 0 ${numerator}/${denominator}"`;
    }
    return `${(feet * 12)} ${numerator}/${denominator}"`;
  } else if ((unitSystem === "metric")) {
    const roundedVal = (Math.round((value / precision)) * precision);
    return `${roundedVal.toFixed(decimalPlaces)}`;
  }
  return null;
}

export function isAttrType(contentType: any | any, ifcUnitTypeName: string, options: { includeSelectTypes?: boolean; } = {}): any | null {
  let { includeSelectTypes = true, } = options;
  let aggregation: any, namedType: any, selectType: any, typeDeclaration: any;
  let curDecl = contentType;
  if ((curDecl instanceof ifcopenshell.ifcopenshell.IfcOpenShellParameterType)) {
    if ((aggregation = curDecl.asAggregationType())) {
      return isAttrType(aggregation.asAggregationType().typeOfElement(), ifcUnitTypeName, { includeSelectTypes });
    }
    if (!((namedType = curDecl.asNamedType()))) {
      return null;
    }
    curDecl = namedType.declaredType();
  }
  if ((curDecl.name() === ifcUnitTypeName)) {
    return curDecl;
  }
  if ((includeSelectTypes && (selectType = curDecl.asSelectType()))) {
    for (const selectItem of selectType.asSelectType().selectList()) {
      if (isAttrType(selectItem, ifcUnitTypeName)) {
        return selectItem;
      }
    }
  }
  if ((typeDeclaration = curDecl.asTypeDeclaration())) {
    return isAttrType(typeDeclaration.declaredType(), ifcUnitTypeName, { includeSelectTypes });
  }
  return null;
}

export type FloatOrSequenceOfFloats = number | Array<FloatOrSequenceOfFloats>;

export function iterElementAndAttributesPerType(ifcFile: ifcopenshell.File, attrTypeName: string): any[] {
  const yielded: any[] = [];
  const schema: any = ifcopenshell.schemaByName(ifcFile.schemaIdentifier());
  for (const element of ifcFile.ids.map((id) => ifcFile.byId(id))) {
    const entity: any = schema.declarationByName(element.isA()).asEntity();
    if (!(entity)) throw new Error("AssertionError: entity");
    const attrs = entity.asEntity().allAttributes();
    const attrsDerived = entity.asEntity().derived();
    for (const [attr, val, isDerived] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(attrs), Array.from<any>(Array.from<any>(element.entries().map(([, v]) => v))), Array.from<any>(attrsDerived))) {
      if (isDerived) {
        continue;
      }
      const attrType: any = attr.typeOfAttribute();
      const baseType = isAttrType(attrType, attrTypeName);
      if ((baseType == null)) {
        continue;
      }
      if ((val == null)) {
        continue;
      }
      if (((val instanceof ifcopenshell.EntityInstance) && !(val.isA(attrTypeName)))) {
        continue;
      } else if ((Array.isArray(val))) {
        if (!(val.length > 0)) {
          continue;
        }
        let val_ = val[0];
        if ((val_ instanceof ifcopenshell.EntityInstance)) {
          for (val_ of val) {
            if (!(val_.isA(attrTypeName))) {
              continue;
            }
            yielded.push([element, attr, val_]);
          }
          continue;
        }
      }
      yielded.push([element, attr, val]);
    }
  }
  return yielded;
}

export function convertFileLengthUnits(ifcFile: ifcopenshell.File, options: { targetUnits?: string; } = {}): ifcopenshell.File {
  let { targetUnits = "METER", } = options;
  let crs: any, crss: any, newLength: any;
  const prefix = getPrefix(targetUnits);
  const siUnit = getUnitName(targetUnits);
  const filePatched = ifcopenshell.File.fromString(ifcFile.toString());
  const oldLength = getProjectUnit(filePatched, "LENGTHUNIT");
  if (siUnit) {
    newLength = api_unit_add_si_unit.addSiUnit(filePatched, { unitType: "LENGTHUNIT", prefix });
  } else {
    targetUnits = targetUnits.toLowerCase();
    if (((imperialTypes[targetUnits] ?? null) !== "LENGTHUNIT")) {
      throw new Error(`Couldn't identify target units "${targetUnits}". The method supports singular unit names like "CENTIMETER", "METER", "FOOT", etc.`);
    }
    newLength = api_unit_add_conversion_based_unit.addConversionBasedUnit(filePatched, { name: targetUnits });
  }
  function convertValue(value: FloatOrSequenceOfFloats): any {
    if (!((Array.isArray(value)))) {
      return convertUnit(value, oldLength, newLength);
    }
    return (Array.from<any>(Array.from<any>(value).map((v: any) => (convertValue(v)))) as any);
  }

  for (const [element, attr, val] of iterElementAndAttributesPerType(filePatched, "IfcLengthMeasure")) {
    if ((val instanceof ifcopenshell.EntityInstance)) {
      val.wrappedValue = convertValue(val.wrappedValue);
    } else {
      const newValue = convertValue(val);
      (element[attr.name()] = newValue);
    }
  }
  for (const context of filePatched.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
    if ((context.Precision != null)) {
      context.Precision = convertUnit(context.Precision, oldLength, newLength);
    }
  }
  let hasMapUnit = false;
  if ((((ifcFile.schema() === "IFC2X3") && Object.keys((crs = util_element.getPset(ifcFile.byType("IfcProject")[0], "ePSet_ProjectedCRS")) ?? {}).length > 0 && ((crs["MapUnit"] ?? null) != null)) || ((ifcFile.schema() !== "IFC2X3") && (crss = ifcFile.byType("IfcProjectedCRS")).length > 0 && crss[0].MapUnit))) {
    hasMapUnit = true;
  }
  if (hasMapUnit) {
    const parameters = util_geolocation.getHelmertTransformationParameters(ifcFile);
    api_georeference_edit_georeferencing.editGeoreferencing(filePatched, { coordinateOperation: ({ "Eastings": parameters.e, "Northings": parameters.n, "OrthogonalHeight": parameters.h, "Scale": (parameters.scale / convertValue(1)) }) });
  }
  const unitAssignment = getUnitAssignment(filePatched);
  unitAssignment.Units = [newLength, ...Array.from<any>(unitAssignment.Units).filter((u: any) => (("UnitType" in Object(u) ? u["UnitType"] : null) !== newLength.UnitType))];
  if (!(filePatched.getTotalInverses(oldLength))) {
    util_element.removeDeep2(filePatched, oldLength);
  }
  return filePatched;
}

export const CONVERTIBLE_FILE_UNIT_TYPES: any = ["AREAUNIT", "VOLUMEUNIT", "FORCEUNIT", "MASSUNIT", "PRESSUREUNIT", "TIMEUNIT"];

export function convertFileUnits(ifcFile: ifcopenshell.File, unitType: string, name: string, options: { prefix?: string; } = {}): ifcopenshell.File {
  let { prefix = null, } = options;
  let attr: any, element: any, newUnit: any, unitAssignment: any, val: any;
  if (!CONVERTIBLE_FILE_UNIT_TYPES.includes(unitType)) {
    throw new Error(`Unsupported unit type ${unitType}. Supported types: ${CONVERTIBLE_FILE_UNIT_TYPES.join(", ")}.`);
  }
  const filePatched = ifcopenshell.File.fromString(ifcFile.toString());
  const oldUnit = getProjectUnit(filePatched, unitType);
  if (unitNames.includes(name.toUpperCase())) {
    newUnit = api_unit_add_si_unit.addSiUnit(filePatched, { unitType, prefix });
  } else if (((imperialTypes[name] ?? null) === unitType)) {
    newUnit = api_unit_add_conversion_based_unit.addConversionBasedUnit(filePatched, { name });
  } else {
    throw new Error(`Couldn't identify ${unitType} "${name}".`);
  }
  const defaultScale = ((unitType === "MASSUNIT") ? 1000.0 : 1.0);
  const scale = ((oldUnit ? getUnitScale(oldUnit) : defaultScale) / getUnitScale(newUnit));
  function convertValue(value: FloatOrSequenceOfFloats): any {
    if (!((Array.isArray(value)))) {
      return (value * scale);
    }
    return (Array.from<any>(Array.from<any>(value).map((v: any) => (convertValue(v)))) as any);
  }

  function hasOwnUnit(element: ifcopenshell.EntityInstance): boolean {
    if (element.isA("IfcMeasureWithUnit")) {
      return true;
    }
    if (element.isA("IfcPropertyTableValue")) {
      return (element.DefiningUnit || element.DefinedUnit);
    }
    if (element.isA("IfcPropertyEnumeratedValue")) {
      return (element.EnumerationReference && element.EnumerationReference.Unit);
    }
    return Boolean(("Unit" in Object(element) ? element["Unit"] : null));
  }

  for ([element, attr, val] of iterElementAndAttributesPerType(filePatched, getUnitMeasureClass(unitType))) {
    if (hasOwnUnit(element)) {
      continue;
    }
    if ((val instanceof ifcopenshell.EntityInstance)) {
      val.wrappedValue = convertValue(val.wrappedValue);
    } else {
      (element[attr.name()] = convertValue(val));
    }
  }
  if (!((unitAssignment = getUnitAssignment(filePatched)))) {
    api_unit_assign_unit.assignUnit(filePatched, { units: [newUnit] });
    return filePatched;
  }
  unitAssignment.Units = [newUnit, ...Array.from<any>(unitAssignment.Units).filter((u: any) => (("UnitType" in Object(u) ? u["UnitType"] : null) !== unitType))];
  if ((oldUnit && !(filePatched.getTotalInverses(oldUnit)))) {
    util_element.removeDeep2(filePatched, oldUnit);
  }
  return filePatched;
}
