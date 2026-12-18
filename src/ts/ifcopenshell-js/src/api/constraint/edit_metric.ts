// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/edit_metric.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editMetric(file: ifcopenshell.File, metric: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (metric[name] = value);
  }
}
