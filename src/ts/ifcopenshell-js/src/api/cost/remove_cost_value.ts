// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/remove_cost_value.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeCostValue(file: ifcopenshell.File, parent: ifcopenshell.EntityInstance, costValue: ifcopenshell.EntityInstance): void {
  let values: any;
  if ((file.getTotalInverses(costValue) === 1)) {
    file.remove(costValue);
  } else if (parent.isA("IfcCostItem")) {
    values = Array.from<any>(parent.CostValues);
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(values, values.indexOf(costValue));
    parent.CostValues = (values.length > 0 ? values : null);
  } else if (parent.isA("IfcConstructionResource")) {
    values = Array.from<any>(parent.BaseCosts);
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(values, values.indexOf(costValue));
    parent.BaseCosts = (values.length > 0 ? values : null);
  } else if (parent.isA("IfcCostValue")) {
    const components = Array.from<any>(parent.Components);
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(components, components.indexOf(costValue));
    parent.Components = (components.length > 0 ? components : null);
  }
}
