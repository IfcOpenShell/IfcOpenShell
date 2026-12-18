// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/add_cost_value.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addCostValue(file: ifcopenshell.File, parent: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let values: any;
  const value = file.create("IfcCostValue");
  if (parent.isA("IfcCostItem")) {
    values = Array.from<any>((parent.CostValues ?? []));
    values.push(value);
    parent.CostValues = values;
  } else if (parent.isA("IfcConstructionResource")) {
    values = Array.from<any>((parent.BaseCosts ?? []));
    values.push(value);
    parent.BaseCosts = values;
  } else if (parent.isA("IfcCostValue")) {
    values = Array.from<any>((parent.Components ?? []));
    values.push(value);
    parent.Components = values;
  }
  return value;
}
