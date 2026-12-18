// Transpiled from src/ifcopenshell-python/ifcopenshell/api/classification/add_reference.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";
import * as util_schema from "../../util/schema.js";

export function addReference(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, options: { reference?: ifcopenshell.EntityInstance | null; identification?: string; name?: string; classification?: ifcopenshell.EntityInstance | null; isLightweight?: boolean; } = {}): ifcopenshell.EntityInstance | null {
  let { reference = null, identification = null, name = null, classification = null, isLightweight = true, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(products, reference, identification, name, classification, isLightweight);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  rooted_products!: Set<ifcopenshell.EntityInstance>;
  non_rooted_products!: Set<ifcopenshell.EntityInstance>;
  execute(products: Array<ifcopenshell.EntityInstance>, reference: any, identification: string, name: string, classification: ifcopenshell.EntityInstance | null, isLightweight: boolean): ifcopenshell.EntityInstance | null {
    if (!(products.length > 0)) {
      return null;
    }
    if (reference) {
      const referenced = util_element.getReferencedElements(reference);
      if (new Set<any>(products).isSubsetOf(referenced)) {
        return reference;
      }
    }
    this.rooted_products = new Set<any>();
    this.non_rooted_products = new Set<any>();
    for (const product of products) {
      if (product.isA("IfcRoot")) {
        this.rooted_products.add(product);
      } else {
        this.non_rooted_products.add(product);
      }
    }
    if (((this.non_rooted_products?.size ?? 0) > 0 && (this.file.schema() === "IFC2X3"))) {
      throw new Error(`Cannot add reference to non-IfcRoot element in IFC2X3: ${this.non_rooted_products}.`);
    }
    if (reference) {
      return this.addFromLibrary(reference, classification, isLightweight);
    }
    return this.addFromIdentification(identification, name, classification);
  }

  addFromIdentification(identification: string, name: string, classification: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance {
    let reference = this.getExistingReference({ identification });
    if (!(reference)) {
      reference = this.file.create("IfcClassificationReference", { Name: name, ReferencedSource: classification });
      if ((this.file.schema() === "IFC2X3")) {
        reference.ItemReference = identification;
      } else {
        reference.Identification = identification;
      }
    }
    this.updateRelationships(reference);
    return reference;
  }

  addFromLibrary(libraryReference: ifcopenshell.EntityInstance, classification: ifcopenshell.EntityInstance | null, isLightweight: boolean): ifcopenshell.EntityInstance {
    let identification: any;
    if (("ItemReference" in Object(libraryReference))) {
      identification = libraryReference.ItemReference;
    } else {
      identification = libraryReference.Identification;
    }
    let reference = this.getExistingReference({ identification });
    if (!(reference)) {
      const migrator = new util_schema.Migrator();
      let oldReferencedSource = undefined;
      let existingClassification = null;
      if (isLightweight) {
        oldReferencedSource = libraryReference.ReferencedSource;
        libraryReference.ReferencedSource = null;
      } else {
        if (!(classification)) throw new Error("AssertionError: classification");
        const classificationName = classification.Name;
        existingClassification = this.file.byType("IfcClassification").filter((c: any) => (c.Name === classificationName));
      }
      reference = migrator.migrate(libraryReference, this.file);
      if (isLightweight) {
        if (!((oldReferencedSource !== undefined))) throw new Error("AssertionError: old_referenced_source is not ...");
        reference.ReferencedSource = classification;
        libraryReference.ReferencedSource = oldReferencedSource;
      } else if (existingClassification?.length > 0) {
        const toDelete = new Set<any>();
        for (const traversedReference of this.file.traverse(reference, -1)) {
          if (traversedReference.ReferencedSource.isA("IfcClassification")) {
            toDelete.add(traversedReference.ReferencedSource);
            traversedReference.ReferencedSource = existingClassification[0];
            break;
          }
        }
        for (const element of toDelete) {
          this.file.remove(element);
        }
      }
    }
    this.updateRelationships(reference);
    return reference;
  }

  getExistingReference(options: { identification?: string; } = {}): ifcopenshell.EntityInstance | null {
    let { identification = null, } = options;
    for (const reference of this.file.byType("IfcClassificationReference")) {
      if ((this.file.schema() === "IFC2X3")) {
        if ((reference.ItemReference === identification)) {
          return reference;
        }
      } else if ((reference.Identification === identification)) {
        return reference;
      }
    }
    return null;
  }

  updateRelationships(reference: any): void {
    let nonRootRel: any, relatedObjects: any, rootRel: any;
    [rootRel, nonRootRel] = [null, null];
    if ((this.rooted_products?.size ?? 0) > 0) {
      if ((this.file.schema() === "IFC2X3")) {
        for (const rel of this.file.byType("IfcRelAssociatesClassification")) {
          if ((rel.RelatingClassification === reference)) {
            rootRel = rel;
            break;
          }
        }
      } else {
        rootRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(reference.ClassificationRefForObjects[Symbol.iterator]().next());
      }
      if (rootRel) {
        relatedObjects = new Set<any>([...new Set<any>(rootRel.RelatedObjects), ...this.rooted_products]);
        rootRel.RelatedObjects = Array.from<any>(relatedObjects);
        api_owner_update_owner_history.updateOwnerHistory(this.file, rootRel);
      } else {
        this.file.create("IfcRelAssociatesClassification", { OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), GlobalId: ifcopenshell.guid.new(), RelatedObjects: Array.from<any>(this.rooted_products), RelatingClassification: reference });
      }
    }
    if ((this.non_rooted_products?.size ?? 0) > 0) {
      nonRootRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(reference.ExternalReferenceForResources[Symbol.iterator]().next());
      if (nonRootRel) {
        relatedObjects = new Set<any>([...new Set<any>(nonRootRel.RelatedResourceObjects), ...this.non_rooted_products]);
        nonRootRel.RelatedResourceObjects = Array.from<any>(relatedObjects);
      } else {
        this.file.create("IfcExternalReferenceRelationship", { RelatingReference: reference, RelatedResourceObjects: Array.from<any>(this.non_rooted_products) });
      }
    }
  }

}
