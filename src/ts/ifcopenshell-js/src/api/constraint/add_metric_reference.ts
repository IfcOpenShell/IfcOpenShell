// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/add_metric_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addMetricReference(file: ifcopenshell.File, metric: ifcopenshell.EntityInstance, referencePath: string): Array<ifcopenshell.EntityInstance> {
  let i: any, reference: any;
  const referencesCreated = [];
  if (referencePath) {
    const attributes = referencePath.split(".");
    for (i = 0; i < attributes.length; i++) {
      if ((i === 0)) {
        reference = file.create("IfcReference");
        reference.AttributeIdentifier = attributes[i];
        metric.ReferencePath = reference;
        referencesCreated.push(reference);
      } else {
        reference = file.create("IfcReference");
        reference.AttributeIdentifier = attributes[i];
        referencesCreated[(i - 1)].InnerReference = reference;
        referencesCreated.push(reference);
      }
    }
  }
  return referencesCreated;
}
