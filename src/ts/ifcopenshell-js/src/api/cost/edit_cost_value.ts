// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/edit_cost_value.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";
import * as util_unit from "../../util/unit.js";

export function editCostValue(file: ifcopenshell.File, costValue: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (let [name, value] of Object.entries<any>(attributes)) {
    if (((name === "AppliedValue") && (value != null))) {
      value = file.create("IfcMonetaryMeasure", [value]);
    } else if ((name === "UnitBasis")) {
      const oldUnitBasis = costValue.UnitBasis;
      if (value) {
        const valueComponent = file.create(util_unit.getUnitMeasureClass(value["UnitComponent"].UnitType), [value["ValueComponent"]]);
        value = file.create("IfcMeasureWithUnit", [valueComponent, value["UnitComponent"]]);
      }
      if (oldUnitBasis) {
        util_element.removeDeep2(file, oldUnitBasis);
      }
    }
    (costValue[name] = value);
  }
}
