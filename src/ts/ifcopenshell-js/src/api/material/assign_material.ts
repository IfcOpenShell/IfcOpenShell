// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/assign_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_material_unassign_material from "../../api/material/unassign_material.js";
import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as tupleKeys from "../../helpers/collections.js";
import * as util_element from "../../util/element.js";
import * as util_representation from "../../util/representation.js";

export function assignMaterial(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, options: { type?: string; material?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> | null {
  let { type = "IfcMaterial", material = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(products, type, material);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  products!: Set<ifcopenshell.EntityInstance>;
  execute(products: Array<ifcopenshell.EntityInstance>, type: string, material: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance | Array<ifcopenshell.EntityInstance> | null {
    let elementType: any, elementTypeMaterial: any, layerSetDirection: any, layerTypesToProducts: any, materialSet: any, materialSetClass: any, materialSetsToProducts: any, product: any, providedMaterialSet: any, rels: any, typesToMaterialSets: any;
    this.products = new Set<any>(products);
    if (!((this.products?.size ?? 0) > 0)) {
      return null;
    }
    const productsToUnassignMaterial = Array.from<any>(this.products).filter((p: any) => util_element.getMaterial(p));
    if (productsToUnassignMaterial.length > 0) {
      api_material_unassign_material.unassignMaterial(this.file, productsToUnassignMaterial);
    }
    if (((type === "IfcMaterial") || (material && !(material.isA("IfcMaterial")) && !(type.endsWith("Usage"))))) {
      return this.assignIfcMaterial(material);
    } else if ((type === "IfcMaterialConstituentSet")) {
      materialSet = this.file.create(type);
      return this.createMaterialAssociation(materialSet);
    } else if ((type === "IfcMaterialLayerSet")) {
      materialSet = this.file.create(type);
      return this.createMaterialAssociation(materialSet);
    } else if ((type === "IfcMaterialLayerSetUsage")) {
      const AXIS3_CLASSES = ["IfcSlab", "IfcSlabStandardCase", "IfcSlabElementedCase", "IfcRoof", "IfcRamp", "IfcPlate", "IfcPlateStandardCase", "IfcCovering", "IfcFurniture"];
      providedMaterialSet = null;
      if (material) {
        providedMaterialSet = material;
        materialSetClass = providedMaterialSet.isA();
        if (!((materialSetClass === "IfcMaterialLayerSet"))) throw new Error(`${materialSetClass} cannot be assiged as a IfcMaterialLayerSetUsage.`);
      }
      layerTypesToProducts = new Map<any, any>();
      typesToMaterialSets = new Map<any, any>();
      for (product of this.products) {
        if ((providedMaterialSet != null)) {
          materialSet = providedMaterialSet;
        } else {
          elementType = util_element.getType(product);
          if (typesToMaterialSets.has(elementType)) {
            materialSet = typesToMaterialSets.get(elementType);
          } else {
            elementTypeMaterial = null;
            if ((elementType != null)) {
              elementTypeMaterial = util_element.getMaterial(elementType);
            }
            if ((elementTypeMaterial && elementTypeMaterial.isA("IfcMaterialLayerSet"))) {
              materialSet = elementTypeMaterial;
            } else {
              materialSet = this.file.create("IfcMaterialLayerSet");
            }
          }
        }
        layerSetDirection = (AXIS3_CLASSES.includes(product.isA()) ? "AXIS3" : "AXIS2");
        const materialLayerType = [materialSet, layerSetDirection];
        (layerTypesToProducts.has(tupleKeys.key(materialLayerType)) ? layerTypesToProducts : layerTypesToProducts.set(tupleKeys.key(materialLayerType), [])).get(tupleKeys.key(materialLayerType)).push(product);
      }
      rels = [...layerTypesToProducts.entries()].map(([[materialSet, layerSetDirection], products]: any) => (this.createLayerSetUsage(materialSet, layerSetDirection, products)));
      return ((rels.length === 1) ? rels[0] : rels);
    } else if ((type === "IfcMaterialProfileSet")) {
      materialSet = this.file.create(type);
      return this.createMaterialAssociation(materialSet);
    } else if ((type === "IfcMaterialProfileSetUsage")) {
      providedMaterialSet = null;
      if (material) {
        providedMaterialSet = material;
        materialSetClass = providedMaterialSet.isA();
        if (!((materialSetClass === "IfcMaterialProfileSet"))) throw new Error(`${materialSetClass} cannot be assiged as a IfcMaterialProfileSetUsage.`);
      }
      materialSetsToProducts = new Map<any, any>();
      typesToMaterialSets = new Map<any, any>();
      for (product of this.products) {
        if ((providedMaterialSet != null)) {
          materialSet = providedMaterialSet;
        } else {
          elementType = util_element.getType(product);
          if (typesToMaterialSets.has(elementType)) {
            materialSet = typesToMaterialSets.get(elementType);
          } else {
            elementTypeMaterial = null;
            if ((elementType != null)) {
              elementTypeMaterial = util_element.getMaterial(elementType);
            }
            if ((elementTypeMaterial && elementTypeMaterial.isA("IfcMaterialProfileSet"))) {
              materialSet = elementTypeMaterial;
            } else {
              materialSet = this.file.create("IfcMaterialProfileSet");
            }
          }
        }
        (materialSetsToProducts.has(materialSet) ? materialSetsToProducts : materialSetsToProducts.set(materialSet, [])).get(materialSet).push(product);
      }
      rels = [];
      for ([materialSet, products] of [...materialSetsToProducts.entries()]) {
        this.updateRepresentationProfile(materialSet, products);
        const materialSetUsage = this.createProfileSetUsage(materialSet);
        rels.push(this.createMaterialAssociation(materialSetUsage, { products }));
      }
      return ((rels.length === 1) ? rels[0] : rels);
    } else if ((type === "IfcMaterialList")) {
      materialSet = this.file.create(type);
      materialSet.Materials = [material];
      return this.createMaterialAssociation(materialSet);
    } else {
      (() => { throw new Error(`Unexpected value: ${type}`); })();
    }
    return null;
  }

  updateRepresentationProfile(materialSet: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>): void {
    let profile = materialSet.CompositeProfile;
    if (((t: any) => !(t) ? t : materialSet.MaterialProfiles)(!(profile))?.length > 0) {
      profile = materialSet.MaterialProfiles[0].Profile;
    }
    if (!(profile)) {
      return null;
    }
    for (const product of products) {
      const representation = util_representation.getRepresentation(product, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
      if (!(representation)) {
        return null;
      }
      for (const subelement of this.file.traverse(representation, -1)) {
        if (subelement.isA("IfcSweptAreaSolid")) {
          subelement.SweptArea = profile;
        }
      }
    }
  }

  createLayerSetUsage(materialSet: ifcopenshell.EntityInstance, layerSetDirection: string, products: Array<ifcopenshell.EntityInstance>): ifcopenshell.EntityInstance {
    const usage = this.file.create("IfcMaterialLayerSetUsage", { ...({ "ForLayerSet": materialSet, "LayerSetDirection": layerSetDirection, "DirectionSense": "POSITIVE", "OffsetFromReferenceLine": 0 }) });
    return this.createMaterialAssociation(usage, { products });
  }

  createProfileSetUsage(materialSet: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    return this.file.create("IfcMaterialProfileSetUsage", { ...({ "ForProfileSet": materialSet }) });
  }

  assignIfcMaterial(material: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance {
    material = (material || this.file.create("IfcMaterial"));
    const rel = this.getRelAssociatesMaterial(material);
    if (!(rel)) {
      return this.createMaterialAssociation(material);
    }
    const previousRelatedObjects = new Set<any>(rel.RelatedObjects);
    rel.RelatedObjects = Array.from<any>(new Set<any>([...previousRelatedObjects, ...this.products]));
    api_owner_update_owner_history.updateOwnerHistory(this.file, rel);
    return rel;
  }

  createMaterialAssociation(relatingMaterial: ifcopenshell.EntityInstance, options: { products?: Array<ifcopenshell.EntityInstance> | null; } = {}): ifcopenshell.EntityInstance {
    let { products = null, } = options;
    if ((products == null)) {
      products = Array.from<any>(this.products);
    }
    return this.file.create("IfcRelAssociatesMaterial", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(this.file), "RelatedObjects": products, "RelatingMaterial": relatingMaterial }) });
  }

  getRelAssociatesMaterial(material: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    if (((this.file.schema() === "IFC2X3") || material.isA("IfcMaterialList"))) {
      return (Array.from<any>(this.file.byType("IfcRelAssociatesMaterial")).filter((r: any) => (r.RelatingMaterial === material))[0] ?? null);
    }
    return ((r: IteratorResult<any>) => (r.done ? null : r.value))(material.AssociatedTo[Symbol.iterator]().next());
  }

}
