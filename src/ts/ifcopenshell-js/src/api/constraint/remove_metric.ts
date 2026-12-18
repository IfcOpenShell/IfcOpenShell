// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/remove_metric.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeMetric(file: ifcopenshell.File, metric: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(metric); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(metric: ifcopenshell.EntityInstance): void {
    if (metric.ReferencePath) {
      const reference = metric.ReferencePath;
      this.deleteReference(reference);
    }
    this.file.remove(metric);
    for (const rel of this.file.byType("IfcRelAssociatesConstraint")) {
      if (!(rel.RelatingConstraint)) {
        const history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
      }
    }
    for (const resourceRel of this.file.byType("IfcResourceConstraintRelationship")) {
      if (!(resourceRel.RelatingConstraint)) {
        this.file.remove(resourceRel);
      }
    }
  }

  deleteReference(reference: ifcopenshell.EntityInstance): void {
    if (reference.InnerReference) {
      this.deleteReference(reference.InnerReference);
    }
    this.file.remove(reference);
  }

}
