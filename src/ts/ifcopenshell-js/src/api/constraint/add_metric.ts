// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/add_metric.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addMetric(file: ifcopenshell.File, objective: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let benchmarkValues: any;
  const metric = file.create("IfcMetric", { ...({ "Name": "Unnamed", "ConstraintGrade": "NOTDEFINED", "Benchmark": "EQUALTO" }) });
  if (objective) {
    benchmarkValues = Array.from<any>((objective.BenchmarkValues ?? []));
    benchmarkValues.push(metric);
    objective.BenchmarkValues = benchmarkValues;
  }
  return metric;
}
