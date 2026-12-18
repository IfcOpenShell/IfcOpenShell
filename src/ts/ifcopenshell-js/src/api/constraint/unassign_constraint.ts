// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/unassign_constraint.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignConstraint(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, constraint: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(products, constraint); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(products_: Array<ifcopenshell.EntityInstance>, constraint: ifcopenshell.EntityInstance): any {
    let rel: any;
    if (!(products_.length > 0)) {
      return null;
    }
    const productsSet = new Set<any>(products_);
    const rels = this.getConstraintRels(constraint);
    let relatedObjects = new Set<any>();
    for (rel of rels) {
      rel.RelatedObjects.forEach((v: any) => relatedObjects.add(v));
    }
    if (!((relatedObjects.intersection(productsSet)?.size ?? 0) > 0)) {
      return null;
    }
    for (rel of rels) {
      relatedObjects = new Set<any>(rel.RelatedObjects);
      if (!((relatedObjects.intersection(productsSet)?.size ?? 0) > 0)) {
        continue;
      }
      Array.from<any>(productsSet).forEach((v: any) => relatedObjects.delete(v));
      if ((relatedObjects?.size ?? 0) > 0) {
        rel.RelatedObjects = Array.from<any>(relatedObjects);
        api_owner_update_owner_history.updateOwnerHistory(this.file, rel);
        continue;
      }
      const history = rel.OwnerHistory;
      this.file.remove(rel);
      if (history) {
        util_element.removeDeep2(this.file, history);
      }
    }
    return null;
  }

  getConstraintRels(cosntraint: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
    const rels = [];
    for (const rel of this.file.getInverse(cosntraint)) {
      if (rel.isA("IfcRelAssociatesConstraint")) {
        rels.push(rel);
      }
    }
    return rels;
  }

}
