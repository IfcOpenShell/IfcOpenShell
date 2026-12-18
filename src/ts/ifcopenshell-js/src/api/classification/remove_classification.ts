// Transpiled from src/ifcopenshell-python/ifcopenshell/api/classification/remove_classification.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeClassification(file: ifcopenshell.File, classification: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(classification); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(classification: ifcopenshell.EntityInstance): void {
    let rel: any;
    const references = this.getReferences(classification);
    for (const reference of references) {
      this.file.remove(reference);
    }
    this.file.remove(classification);
    for (rel of this.file.byType("IfcRelAssociatesClassification")) {
      if (!(rel.RelatingClassification)) {
        const history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
      }
    }
    if ((this.file.schema() !== "IFC2X3")) {
      for (rel of this.file.byType("IfcExternalReferenceRelationship")) {
        if (!(rel.RelatingReference)) {
          this.file.remove(rel);
        }
      }
    }
  }

  getReferences(classification: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
    let reference: any;
    const results = [];
    if ((this.file.schema() === "IFC2X3")) {
      for (reference of this.file.byType("IfcClassificationReference")) {
        if ((reference.ReferencedSource === classification)) {
          results.push(reference);
        }
      }
    } else {
      for (reference of classification.HasReferences) {
        results.push(reference);
        results.push(...(this.getReferences(reference) as any));
      }
    }
    return results;
  }

}
