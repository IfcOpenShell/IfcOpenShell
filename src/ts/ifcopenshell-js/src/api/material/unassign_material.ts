// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/unassign_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignMaterial(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(products); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(products: Array<ifcopenshell.EntityInstance>): void {
    if (!(products.length > 0)) {
      return null;
    }
    this.products = new Set<any>(products);
    this.removeMaterialUsagesFromTypes();
    this.unassignMaterials();
  }

  removeMaterialUsagesFromTypes(): void {
    const occurrences = new Set<any>();
    for (const product of this.products) {
      if (!(product.isA("IfcTypeObject"))) {
        continue;
      }
      const material = util_element.getMaterial(product);
      if ((!(material) || !["IfcMaterialLayerSet", "IfcMaterialProfileSet"].includes(material.isA()))) {
        continue;
      }
      for (const occurrence of util_element.getTypes(product)) {
        const usage = util_element.getMaterial(occurrence, { shouldInherit: false });
        if ((usage && ((usage.isA("IfcMaterialLayerSetUsage") && (usage.ForLayerSet === material)) || (usage.isA("IfcMaterialProfileSetUsage") && (usage.ForProfileSet === material))))) {
          occurrences.add(occurrence);
        }
      }
    }
    if ((occurrences?.size ?? 0) > 0) {
      const usecase = new Usecase();
      usecase.file = this.file;
      usecase.products = occurrences;
      usecase.unassignMaterials();
    }
  }

  unassignMaterials(): void {
    let associations: any;
    associations = new Set<any>();
    for (const product of this.products) {
      product.HasAssociations.forEach((v: any) => associations.add(v));
    }
    while ((associations?.size ?? 0) > 0) {
      const rel = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(associations[Symbol.iterator]().next());
      if (!(rel.isA("IfcRelAssociatesMaterial"))) {
        associations.delete(rel);
      } else {
        const material = rel.RelatingMaterial;
        const relatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(this.products));
        if (["IfcMaterialLayerSetUsage", "IfcMaterialProfileSetUsage"].includes(material.isA())) {
          const materialInverses = new Set<any>(this.file.getInverse(material));
          if ((materialInverses.isSubsetOf(associations) && !((relatedObjects?.size ?? 0) > 0))) {
            this.file.remove(material);
          }
        }
        associations.delete(rel);
        if (!((relatedObjects?.size ?? 0) > 0)) {
          const history = rel.OwnerHistory;
          this.file.remove(rel);
          if (history) {
            util_element.removeDeep2(this.file, history);
          }
          continue;
        }
        rel.RelatedObjects = Array.from<any>(relatedObjects);
        api_owner_update_owner_history.updateOwnerHistory(this.file, rel);
      }
    }
  }

}
