// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/assign_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getPrefix, getUnitAssignment as unitGetUnitAssignment, getUnitName, siConversions } from "../../util/unit.js";

export type UnitDict = {
  is_metric: boolean;
  raw: string;
};

export function assignUnit(file: ifcopenshell.File, options: { units?: Array<ifcopenshell.EntityInstance> | null; length?: UnitDict | null; area?: UnitDict | null; volume?: UnitDict | null; } = {}): ifcopenshell.EntityInstance {
  let { units = null, length = null, area = null, volume = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(units, length, area, volume);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(units: any, length: UnitDict | null, area: UnitDict | null, volume: UnitDict | null): ifcopenshell.EntityInstance {
    if (!(units?.length > 0)) {
      units = [];
      for (const [unitType, data] of ([["length", ((Object.keys(length ?? {}).length > 0) ? length : ({ "is_metric": true, "raw": "MILLIMETERS" }))], ["area", ((Object.keys(area ?? {}).length > 0) ? area : ({ "is_metric": true, "raw": "METERS" }))], ["volume", ((Object.keys(volume ?? {}).length > 0) ? volume : ({ "is_metric": true, "raw": "METERS" }))]] as const)) {
        if (data["is_metric"]) {
          units.push(this.createMetricUnit(unitType, data));
        } else {
          units.push(this.createImperialUnit(unitType, data));
        }
      }
    }
    const unitAssignment = this.getUnitAssignment();
    this.assignUnits(unitAssignment, units);
    return unitAssignment;
  }

  getUnitAssignment(): ifcopenshell.EntityInstance {
    let unitAssignment: any;
    if (!((unitAssignment = unitGetUnitAssignment(this.file)))) {
      unitAssignment = this.file.create("IfcUnitAssignment");
      this.file.byType("IfcProject")[0].UnitsInContext = unitAssignment;
    }
    return unitAssignment;
  }

  assignUnits(unitAssignment: any, newUnits: Array<ifcopenshell.EntityInstance>): void {
    const newUnitTypes = newUnits.map((u: any) => ((!(u.isA("IfcMonetaryUnit")) ? u.UnitType : u.isA())));
    const units = new Set<any>((unitAssignment.Units ?? []).filter((u: any) => (!newUnitTypes.includes(u.isA()) && !newUnitTypes.includes(("UnitType" in Object(u) ? u["UnitType"] : null)))));
    for (const unit of newUnits) {
      units.add(unit);
    }
    unitAssignment.Units = Array.from<any>(units);
  }

  createMetricUnit(unitType: string, data: UnitDict): ifcopenshell.EntityInstance {
    let typePrefix = "";
    if ((unitType === "area")) {
      typePrefix = "SQUARE_";
    } else if ((unitType === "volume")) {
      typePrefix = "CUBIC_";
    }
    return this.file.create("IfcSIUnit", [null, `${unitType.toUpperCase()}UNIT`, getPrefix(data["raw"]), (typePrefix + getUnitName(data["raw"]))]);
  }

  createImperialUnit(unitType: string, data: UnitDict): ifcopenshell.EntityInstance {
    let dimensionalExponents: any, name: any, namePrefix: any;
    if ((unitType === "length")) {
      dimensionalExponents = this.file.create("IfcDimensionalExponents", [1, 0, 0, 0, 0, 0, 0]);
      namePrefix = "";
    } else if ((unitType === "area")) {
      dimensionalExponents = this.file.create("IfcDimensionalExponents", [2, 0, 0, 0, 0, 0, 0]);
      namePrefix = "square";
    } else if ((unitType === "volume")) {
      dimensionalExponents = this.file.create("IfcDimensionalExponents", [3, 0, 0, 0, 0, 0, 0]);
      namePrefix = "cubic";
    } else {
      if (!(false)) throw new Error(unitType);
    }
    const siUnit = this.file.create("IfcSIUnit", [null, `${unitType.toUpperCase()}UNIT`, null, `${(namePrefix ? (namePrefix.toUpperCase() + "_") : "")}METRE`]);
    if ((data["raw"] === "INCHES")) {
      name = `${(namePrefix ? (namePrefix + " ") : "")}inch`;
    } else if ((data["raw"] === "FEET")) {
      name = `${(namePrefix ? (namePrefix + " ") : "")}foot`;
    } else if ((data["raw"] === "MILES")) {
      name = `${(namePrefix ? (namePrefix + " ") : "")}mile`;
    } else if ((data["raw"] === "THOU")) {
      name = `${(namePrefix ? (namePrefix + " ") : "")}thou`;
    } else {
      if (!(false)) throw new Error(String(data));
    }
    const valueComponent = this.file.create("IfcReal", { ...({ "wrappedValue": siConversions[name] }) });
    const conversionFactor = this.file.create("IfcMeasureWithUnit", [valueComponent, siUnit]);
    return this.file.create("IfcConversionBasedUnit", [dimensionalExponents, `${unitType.toUpperCase()}UNIT`, name, conversionFactor]);
  }

}
