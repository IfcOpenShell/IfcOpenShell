// Transpiled from src/ifcopenshell-python/ifcopenshell/api/constraint/assign_constraint.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignConstraint(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, constraint: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(products, constraint);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(products: Array<ifcopenshell.EntityInstance>, constraint: ifcopenshell.EntityInstance): any {
    let rel: any;
    if (!(products.length > 0)) {
      return null;
    }
    const productsSet = new Set<any>(products);
    const rels = this.getConstraintRels(constraint);
    let relatedObjects = new Set<any>();
    for (rel of rels) {
      rel.RelatedObjects.forEach((v: any) => relatedObjects.add(v));
    }
    const productsToAssign = ((other: Set<any>) => new Set<any>([...productsSet].filter((v: any) => !other.has(v))))(new Set<any>(relatedObjects));
    if (!((productsToAssign?.size ?? 0) > 0)) {
      return rels[0];
    }
    rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(rels[Symbol.iterator]().next());
    if (rel) {
      relatedObjects = new Set<any>([...new Set<any>(rel.RelatedObjects), ...productsToAssign]);
      rel.RelatedObjects = Array.from<any>(relatedObjects);
      api_owner_update_owner_history.updateOwnerHistory(this.file, rel);
      return rel;
    }
    return this.file.create("IfcRelAssociatesConstraint", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(this.file), "RelatingConstraint": constraint, "RelatedObjects": Array.from<any>(productsToAssign) }) });
  }

  getConstraintRels(constraint: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
    const rels = [];
    for (const rel of this.file.getInverse(constraint)) {
      if (rel.isA("IfcRelAssociatesConstraint")) {
        rels.push(rel);
      }
    }
    return rels;
  }

}
