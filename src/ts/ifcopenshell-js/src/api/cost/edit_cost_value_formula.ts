// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/edit_cost_value_formula.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_cost_add_cost_value from "../../api/cost/add_cost_value.js";
import * as util_cost from "../../util/cost.js";

export function editCostValueFormula(file: ifcopenshell.File, costValue: ifcopenshell.EntityInstance, formula: string): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(costValue, formula); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(costValue: ifcopenshell.EntityInstance, formula: string): void {
    let data: any;
    try {
      data = util_cost.unserialiseCostValue(formula, costValue);
    } catch (error) {
      return null;
    }
    this.editCostValue(data);
  }

  editCostValue(data: { [key: string]: any }, options: { parent?: ifcopenshell.EntityInstance | null; } = {}): void {
    let { parent = null, } = options;
    let appliedValue: any, ifc: any;
    ifc = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(data, "ifc");
    if (!(ifc)) {
      ifc = api_cost_add_cost_value.addCostValue(this.file, parent);
    }
    if (Object.hasOwn(data as object, "AppliedValue")) {
      appliedValue = data["AppliedValue"];
      if (appliedValue) {
        ifc.AppliedValue = this.file.create("IfcMonetaryMeasure", [appliedValue]);
      } else {
        ifc.AppliedValue = null;
      }
    }
    ifc.Category = (Object.hasOwn(data as object, "Category") ? data["Category"] : null);
    ifc.ArithmeticOperator = (Object.hasOwn(data as object, "ArithmeticOperator") ? data["ArithmeticOperator"] : null);
    if (Object.hasOwn(data as object, "Components")) {
      for (const component of data["Components"]) {
        this.editCostValue(component, { parent: ifc });
      }
    }
  }

}
