// Transpiled from src/ifcopenshell-python/ifcopenshell/api/project/append_asset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_context_add_context from "../../api/context/add_context.js";
import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as api_owner_settings from "../../api/owner/settings.js";
import * as api_type_assign_type from "../../api/type/assign_type.js";
import * as util_element from "../../util/element.js";
import * as util_geolocation from "../../util/geolocation.js";
import * as util_placement from "../../util/placement.js";
import * as util_unit from "../../util/unit.js";

export type APPENDABLE_ASSET = "IfcTypeProduct" | "IfcProduct" | "IfcMaterial" | "IfcCostSchedule" | "IfcProfileDef" | "IfcPresentationStyle";

export const APPENDABLE_ASSET_TYPES: Array<APPENDABLE_ASSET> = ["IfcTypeProduct", "IfcProduct", "IfcMaterial", "IfcCostSchedule", "IfcProfileDef", "IfcPresentationStyle"];

export const MATERIAL_SETS: any = ["IfcMaterialLayerSet", "IfcMaterialConstituentSet", "IfcMaterialProfileSet"];

export function appendAsset(file: ifcopenshell.File, library: ifcopenshell.File, element: ifcopenshell.EntityInstance, options: { reuseIdentities?: Map<number, ifcopenshell.EntityInstance> | null; assumeAssetUniquenessByName?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { reuseIdentities = null, assumeAssetUniquenessByName = true, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  if ((reuseIdentities == null)) {
    reuseIdentities = new Map<any, any>();
  }
  return usecase.execute(library, element, reuseIdentities, assumeAssetUniquenessByName);
}

export class SafeRemovalContext {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  
  file!: ifcopenshell.File;
  reuse_identities!: Map<number, ifcopenshell.EntityInstance>;
  assume_asset_uniqueness_by_name!: boolean;
  
  constructor(ifcFile: ifcopenshell.File, reuseIdentities: Map<number, ifcopenshell.EntityInstance>, assumeAssetUniquenessByName: boolean) {
    this.file = ifcFile;
    this.reuse_identities = reuseIdentities;
    this.assume_asset_uniqueness_by_name = assumeAssetUniquenessByName;
  }

  __enter__(): void {
    if (!(this.assume_asset_uniqueness_by_name)) {
      return null;
    }
    util_element.batchRemoveDeep2(this.file);
  }

  __exit__(...args: any[]): void {
    let element: any, identity: any, removedIdentities: any;
    if (!(this.assume_asset_uniqueness_by_name)) {
      return null;
    }
    removedIdentities = new Map<any, any>();
    if (!((this.file.toDelete != null))) throw new Error("AssertionError: self.file.to_delete is not None");
    const removedElements = this.file.toDelete;
    for ([identity, element] of [...this.reuse_identities.entries()]) {
      if (removedElements.has(element)) {
        removedIdentities.set(element, identity);
      }
    }
    if (!((removedIdentities.size === removedElements.size))) throw new Error("AssertionError: len(removed_identities) == len(removed_elements)");
    for (element of this.file.toDelete) {
      if (this.file.toDelete.has(element)) {
        this.file.remove(element);
      }
    }
    this.file.toDelete = null;
    for (identity of [...removedIdentities.values()]) {
      this.reuse_identities.delete(identity);
    }
  }

}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  library!: ifcopenshell.File;
  element!: ifcopenshell.EntityInstance;
  
  assume_asset_uniqueness_by_name!: boolean;
  whitelisted_inverse_attributes!: { [key: string]: Array<string> };
  added_elements!: Map<number, ifcopenshell.EntityInstance>;
  
  reuse_identities!: Map<number, ifcopenshell.EntityInstance>;
  
  execute(library: ifcopenshell.File, element: ifcopenshell.EntityInstance, reuseIdentities: Map<number, ifcopenshell.EntityInstance>, assumeAssetUniquenessByName: boolean): ifcopenshell.EntityInstance | null {
    this.library = library;
    this.element = element;
    this.added_elements = new Map<any, any>();
    this.reuse_identities = reuseIdentities;
    this.whitelisted_inverse_attributes = ({  });
    this.base_material_class = ((this.file.schema() === "IFC2X3") ? "IfcMaterial" : "IfcMaterialDefinition");
    this.assume_asset_uniqueness_by_name = assumeAssetUniquenessByName;
    if (element.isA("IfcTypeProduct")) {
      this.target_class = "IfcTypeProduct";
      return this.appendTypeProduct(element);
    } else if (element.isA("IfcProduct")) {
      this.target_class = "IfcProduct";
      return this.appendProduct(element);
    } else if (element.isA("IfcMaterial")) {
      this.target_class = "IfcMaterial";
      return this.appendMaterial(element);
    } else if (element.isA("IfcCostSchedule")) {
      this.target_class = "IfcCostSchedule";
      return this.appendCostSchedule(element);
    } else if (element.isA("IfcProfileDef")) {
      this.target_class = "IfcProfileDef";
      return this.appendProfileDef(element);
    } else if (element.isA("IfcPresentationStyle")) {
      this.target_class = "IfcPresentationStyle";
      return this.appendPresentationStyle(element);
    }
    return null;
  }

  byGuid(guid: string): ifcopenshell.EntityInstance | null {
    try {
      return this.file.byGuid(guid);
    } catch (error) {
      return null;
    }
    return null;
  }

  materialSetsAreEqual(set1: ifcopenshell.EntityInstance, set2: ifcopenshell.EntityInstance): boolean {
    if ((set1.isA() !== set2.isA())) {
      return false;
    }
    const ifcClass = set1.isA();
    if ((ifcClass === "IfcMaterialLayerSet")) {
      const layers1 = (set1.MaterialLayers ?? []);
      const layers2 = (set2.MaterialLayers ?? []);
      if ((layers1.length !== layers2.length)) {
        return false;
      }
      for (const [l1, l2] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(layers1), Array.from<any>(layers2))) {
        if (((l1.Material == null) !== (l2.Material == null))) {
          return false;
        }
        if ((l1.Material && (l1.Material.Name !== l2.Material.Name))) {
          return false;
        }
        if ((l1.LayerThickness !== l2.LayerThickness)) {
          return false;
        }
      }
    } else if ((ifcClass === "IfcMaterialConstituentSet")) {
      const constituents1 = (set1.MaterialConstituents ?? []);
      const constituents2 = (set2.MaterialConstituents ?? []);
      if ((constituents1.length !== constituents2.length)) {
        return false;
      }
      for (const [c1, c2] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(constituents1), Array.from<any>(constituents2))) {
        if (((c1.Material == null) !== (c2.Material == null))) {
          return false;
        }
        if ((c1.Material && (c1.Material.Name !== c2.Material.Name))) {
          return false;
        }
        if ((c1.Name !== c2.Name)) {
          return false;
        }
      }
    } else if ((ifcClass === "IfcMaterialProfileSet")) {
      const profiles1 = (set1.MaterialProfiles ?? []);
      const profiles2 = (set2.MaterialProfiles ?? []);
      if ((profiles1.length !== profiles2.length)) {
        return false;
      }
      for (const [p1, p2] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(profiles1), Array.from<any>(profiles2))) {
        if (((p1.Material == null) !== (p2.Material == null))) {
          return false;
        }
        if ((p1.Material && (p1.Material.Name !== p2.Material.Name))) {
          return false;
        }
        if (((p1.Profile == null) !== (p2.Profile == null))) {
          return false;
        }
        if (p1.Profile) {
          const profileName1 = ("ProfileName" in Object(p1.Profile) ? p1.Profile["ProfileName"] : null);
          const profileName2 = ("ProfileName" in Object(p2.Profile) ? p2.Profile["ProfileName"] : null);
          if ((profileName1 !== profileName2)) {
            return false;
          }
        }
      }
    }
    return true;
  }

  getExistingElement(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    let attrName: any, ifcClass: any, name: any;
    if (this.added_elements.has(element.id())) {
      return this.added_elements.get(element.id());
    }
    if (element.isA("IfcRoot")) {
      return this.byGuid(element.GlobalId);
    } else if (!(this.assume_asset_uniqueness_by_name)) {
      return null;
    } else if (element.isA("IfcMaterial")) {
      name = element.Name;
      return (Array.from<any>(this.file.byType("IfcMaterial")).filter((e: any) => (e.Name === name))[0] ?? null);
    } else if (MATERIAL_SETS.includes(element.isA())) {
      ifcClass = element.isA();
      const nameAttr = ((ifcClass === "IfcMaterialLayerSet") ? "LayerSetName" : "Name");
      const materialSetName = element[nameAttr];
      if ((materialSetName == null)) {
        return null;
      }
      for (const candidate of this.file.byType(ifcClass)) {
        if ((candidate[nameAttr] === materialSetName)) {
          if (this.materialSetsAreEqual(element, candidate)) {
            return candidate;
          }
        }
      }
      return null;
    } else if (element.isA("IfcProfileDef")) {
      const profileName = element.ProfileName;
      if ((profileName == null)) {
        return null;
      }
      return (Array.from<any>(this.file.byType("IfcProfileDef")).filter((e: any) => (e.ProfileName === profileName))[0] ?? null);
    } else if (element.isA("IfcPresentationStyle")) {
      name = element.Name;
      if ((name == null)) {
        return null;
      }
      return (Array.from<any>(this.file.byType(element.isA())).filter((e: any) => (e.Name === name))[0] ?? null);
    } else if (((ifcClass = element.isA()) === "IfcOrganization")) {
      attrName = ((this.file.schema() === "IFC2X3") ? "Id" : "Identification");
      const orgId = element[attrName];
      if ((orgId != null)) {
        return (Array.from<any>(this.file.byType("IfcOrganization")).filter((e: any) => (e[attrName] === orgId))[0] ?? null);
      }
    } else if ((ifcClass === "IfcPerson")) {
      attrName = ((this.file.schema() === "IFC2X3") ? "Id" : "Identification");
      const personId = element[attrName];
      if ((personId != null)) {
        return (Array.from<any>(this.file.byType("IfcPerson")).filter((e: any) => (e[attrName] === personId))[0] ?? null);
      }
    } else {
      return null;
    }
    return null;
  }

  appendMaterial(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    this.whitelisted_inverse_attributes = ({ "IfcMaterial": ["HasExternalReferences", "HasProperties", "HasRepresentation"] });
    this.existing_contexts = Array.from<any>(this.file.byType("IfcGeometricRepresentationContext"));
    const newElement = this.addElement(element);
    if (newElement.HasRepresentation?.length > 0) {
      this.reuseExistingContexts();
    }
    return newElement;
  }

  appendCostSchedule(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    this.whitelisted_inverse_attributes = ({ "IfcCostSchedule": ["Controls"], "IfcCostItem": ["IsNestedBy"] });
    return this.addElement(element);
  }

  appendProfileDef(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    this.whitelisted_inverse_attributes = ({ "IfcProfileDef": ["HasProperties"] });
    return this.addElement(element);
  }

  appendPresentationStyle(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    this.whitelisted_inverse_attributes = ({  });
    return this.addElement(element);
  }

  appendTypeProduct(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    this.whitelisted_inverse_attributes = ({ "IfcObjectDefinition": ["HasAssociations"], "IfcDistributionElementType": ["IsNestedBy"], [this.base_material_class]: ["HasExternalReferences", "HasProperties", "HasRepresentation"], "IfcRepresentationItem": ["StyledByItem", "LayerAssignment"], "IfcRepresentation": ["LayerAssignments"], "IfcProductDefinitionShape": ["HasShapeAspects"], "IfcRepresentationMap": ["HasShapeAspects"] });
    this.existing_contexts = Array.from<any>(this.file.byType("IfcGeometricRepresentationContext"));
    const newElement = this.addElement(element);
    this.reuseExistingContexts();
    return newElement;
  }

  appendProduct(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    this.whitelisted_inverse_attributes = ({ "IfcObjectDefinition": ["HasAssociations"], "IfcObject": ["IsDefinedBy.IfcRelDefinesByProperties"], "IfcElement": ["HasOpenings"], "IfcDistributionElement": ["IsNestedBy"], [this.base_material_class]: ["HasExternalReferences", "HasProperties", "HasRepresentation"], "IfcRepresentationItem": ["StyledByItem", ((this.file.schema() === "IFC2X3") ? "LayerAssignments" : "LayerAssignment")], "IfcRepresentation": ["LayerAssignments"], "IfcProductDefinitionShape": ["HasShapeAspects"], "IfcRepresentationMap": ["HasShapeAspects"] });
    this.existing_contexts = Array.from<any>(this.file.byType("IfcGeometricRepresentationContext"));
    const newElement = this.addElement(element);
    this.reuseExistingContexts();
    const placement = newElement.ObjectPlacement;
    if ((placement != null)) {
      let matrix = util_placement.getPlacement({ placement });
      matrix = util_geolocation.autoLocal2global(this.library, matrix);
      matrix = util_geolocation.autoGlobal2local(this.file, matrix);
      {
        const manager: any = new SafeRemovalContext(this.file, this.reuse_identities, this.assume_asset_uniqueness_by_name);
        manager.__enter__();
        try {
          api_geometry_edit_object_placement.editObjectPlacement(this.file, newElement, { matrix, isSi: false });
        } finally {
          manager.__exit__(null, null, null);
        }
      }
    }
    const elementType = util_element.getType(element);
    if (elementType) {
      api_owner_settings.factoryReset();
      const newType = appendAsset(this.file, this.library, elementType, { reuseIdentities: this.reuse_identities });
      api_type_assign_type.assignType(this.file, [newElement], newType, { shouldMapRepresentations: false });
      api_owner_settings.restore();
    }
    return newElement;
  }

  addElement(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    if ((element.id() === 0)) {
      return null;
    }
    let existingElement = this.getExistingElement(element);
    if (existingElement) {
      return existingElement;
    }
    const new_ = this.fileAdd(element);
    this.added_elements.set(element.id(), new_);
    this.checkInverses(element);
    const subelementQueue = Array.from<any>(this.library.traverse(element, 1).slice(1));
    while (subelementQueue.length > 0) {
      const subelement = subelementQueue.shift();
      existingElement = this.getExistingElement(subelement);
      if (existingElement) {
        this.added_elements.set(subelement.id(), existingElement);
        if (!(this.hasWhitelistedInverses(existingElement))) {
          this.checkInverses(subelement);
        }
      } else {
        this.added_elements.set(subelement.id(), this.fileAdd(subelement));
        this.checkInverses(subelement);
        subelementQueue.push(...(this.library.traverse(subelement, 1).slice(1) as any));
      }
    }
    return new_;
  }

  hasWhitelistedInverses(element: ifcopenshell.EntityInstance): boolean {
    let value: any;
    for (const [sourceClass, attributes] of Object.entries<any>(this.whitelisted_inverse_attributes)) {
      if (!(element.isA(sourceClass))) {
        continue;
      }
      for (let attribute of attributes) {
        let attributeClass = null;
        if (attribute.includes(".")) {
          [attribute, attributeClass] = attribute.split(".");
        }
        value = (attribute in Object(element) ? element[attribute] : []);
        if (attributeClass) {
          for (const subvalue of value) {
            if (subvalue.isA(attributeClass)) {
              return true;
            }
          }
        } else if (value.length > 0) {
          return true;
        }
      }
    }
    return false;
  }

  checkInverses(element: ifcopenshell.EntityInstance): void {
    for (const [sourceClass, attributes] of Object.entries<any>(this.whitelisted_inverse_attributes)) {
      if (!(element.isA(sourceClass))) {
        continue;
      }
      for (let attribute of attributes) {
        let attributeClass = null;
        if (attribute.includes(".")) {
          [attribute, attributeClass] = attribute.split(".");
        }
        for (const inverse of (attribute in Object(element) ? element[attribute] : [])) {
          if ((attributeClass && inverse.isA(attributeClass))) {
            this.addInverseElement(inverse);
          } else if (!(attributeClass)) {
            this.addInverseElement(inverse);
          }
        }
      }
    }
  }

  addInverseElement(element: ifcopenshell.EntityInstance): void {
    let new_: any;
    let skipNotReusedEntitiesAttrI = null;
    if (element.isA("IfcPresentationLayerAssignment")) {
      skipNotReusedEntitiesAttrI = 2;
    }
    const elementIdentity = element.identity();
    let existingRel = null;
    if (((new_ = (this.reuse_identities.has(elementIdentity) ? this.reuse_identities.get(elementIdentity) : null)) != null)) {
      if (!(new_.isA("IfcRelationship"))) {
        return null;
      }
    } else if ((element.isA("IfcRelationship") && (existingRel = this.byGuid(element.GlobalId)))) {
      new_ = existingRel;
    } else {
      new_ = this.file.create(element.isA());
      this.reuse_identities.set(elementIdentity, new_);
    }
    for (const [i, attribute] of Array.from<any>(element.entries().map(([, v]) => v)).entries()) {
      let newAttribute = null;
      if ((attribute instanceof ifcopenshell.EntityInstance)) {
        if ((["IfcRelVoidsElement", "IfcRelProjectsElement"].includes(element.isA()) || !(this.isAnotherAsset(attribute)))) {
          newAttribute = this.addElement(attribute);
        }
      } else if (((Array.isArray(attribute)) && attribute.length > 0 && (attribute[0] instanceof ifcopenshell.EntityInstance))) {
        newAttribute = [];
        for (let item of attribute) {
          if (this.isAnotherAsset(item)) {
            continue;
          }
          if (((skipNotReusedEntitiesAttrI != null) && (i === skipNotReusedEntitiesAttrI))) {
            const identity = item.identity();
            if (((item = (this.reuse_identities.has(identity) ? this.reuse_identities.get(identity) : null)) == null)) {
              continue;
            }
          } else {
            item = this.addElement(item);
          }
          newAttribute.push(item);
        }
        if (existingRel) {
          newAttribute.push(...(existingRel[i] as any));
          newAttribute = Array.from<any>(new Set<any>(newAttribute.entries().map(([, v]) => v)));
        }
      } else {
        newAttribute = attribute;
      }
      if ((newAttribute != null)) {
        new_.set(i, newAttribute);
      }
    }
  }

  isAnotherAsset(element: ifcopenshell.EntityInstance): boolean {
    if ((element === this.element)) {
      return false;
    } else if ((element.isA("IfcRoot") && (this.byGuid(element.GlobalId) != null))) {
      return false;
    } else if (element.isA("IfcDistributionPort")) {
      return false;
    } else if (element.isA(this.target_class)) {
      return true;
    } else if (((this.target_class === "IfcProduct") && element.isA("IfcTypeProduct"))) {
      return true;
    } else if (((this.target_class === "IfcTypeProduct") && element.isA("IfcProduct"))) {
      return true;
    }
    return false;
  }

  reuseExistingContexts(): void {
    let addedContext: any;
    let addedContexts = new Set<any>(Array.from<any>([...this.added_elements.values()]).filter((e: any) => e.isA("IfcGeometricRepresentationContext")));
    Array.from<any>(new Set<any>(this.existing_contexts)).forEach((v: any) => addedContexts.delete(v));
    const sortedAddedContexts = Array.from<any>(addedContexts).filter((c: any) => (c.isA() === "IfcGeometricRepresentationContext"));
    sortedAddedContexts.push(...(Array.from<any>(addedContexts).filter((c: any) => (c.isA() === "IfcGeometricRepresentationSubContext")) as any));
    for (addedContext of sortedAddedContexts) {
      let equivalentExistingContext = this.getEquivalentExistingContext(addedContext);
      if (!(equivalentExistingContext)) {
        equivalentExistingContext = this.createEquivalentContext(addedContext);
      }
      for (const inverse of this.file.getInverse(addedContext)) {
        util_element.replaceAttribute(inverse, addedContext, equivalentExistingContext);
      }
    }
    {
      const manager: any = new SafeRemovalContext(this.file, this.reuse_identities, this.assume_asset_uniqueness_by_name);
      manager.__enter__();
      try {
        for (addedContext of addedContexts) {
          util_element.removeDeep2(this.file, addedContext);
        }
      } finally {
        manager.__exit__(null, null, null);
      }
    }
  }

  getEquivalentExistingContext(addedContext: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    for (const context of this.existing_contexts) {
      if ((context.isA() !== addedContext.isA())) {
        continue;
      }
      if (context.isA("IfcGeometricRepresentationSubContext")) {
        if (((context.ContextType === addedContext.ContextType) && (context.ContextIdentifier === addedContext.ContextIdentifier) && (context.TargetView === addedContext.TargetView))) {
          return context;
        }
      } else if (((context.ContextType === addedContext.ContextType) && (context.ContextIdentifier === addedContext.ContextIdentifier))) {
        return context;
      }
    }
    return null;
  }

  createEquivalentContext(addedContext: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    let context: any;
    if (addedContext.isA("IfcGeometricRepresentationSubContext")) {
      let parent = this.getEquivalentExistingContext(addedContext.ParentContext);
      if (!(parent)) {
        parent = this.createEquivalentContext(addedContext.ParentContext);
        this.existing_contexts.push(parent);
      }
      context = api_context_add_context.addContext(this.file, { contextType: addedContext.ContextType, contextIdentifier: addedContext.ContextIdentifier, targetView: addedContext.TargetView, parent });
    } else {
      context = api_context_add_context.addContext(this.file, { contextType: addedContext.ContextType, contextIdentifier: addedContext.ContextIdentifier });
    }
    this.existing_contexts.push(context);
    return context;
  }

  fileAdd(element: ifcopenshell.EntityInstance, options: { conversionFactor?: number | null; } = {}): ifcopenshell.EntityInstance {
    let { conversionFactor = null, } = options;
    let addedElement: any, attrIndex: any, attrName: any, attrValue: any, attributes: any, attrs: any, currentScale: any, existingOrg: any, ifcFile: any, libraryScale: any, org: any, person: any, subelement_: any, subelementId: any, tuple_: any;
    const getConversionFactor = (): number => {
      if ((conversionFactor != null)) {
        return conversionFactor;
      }
      const libraryScale = util_unit.calculateUnitScale(this.library);
      const currentScale = util_unit.calculateUnitScale(ifcFile);
      conversionFactor = (libraryScale / currentScale);
      return conversionFactor;
    };

    ifcFile = this.file;
    if ((!(this.assume_asset_uniqueness_by_name) || (element.id() === 0))) {
      if (element.isA("IfcLengthMeasure")) {
        return ifcFile.create(element.isA(), [(element.wrappedValue * getConversionFactor())]);
      }
      return ifcFile.add(element);
    }
    const reuseIdentities = this.reuse_identities;
    let elementIdentity = element.identity();
    if ((addedElement = (reuseIdentities.has(elementIdentity) ? reuseIdentities.get(elementIdentity) : null))) {
      return addedElement;
    }
    let ifcClass = element.isA();
    let attributes_ = null;
    const getAttributes = (): Array<any> => {
      if ((attributes_ != null)) {
        return attributes_;
      }
      attributes_ = element.declaration().asEntity().allAttributes();
      return attributes_;
    };

    const getExistingElement_ = (subelement: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null => {
      let subelement_: any;
      const elementIdentity = subelement.identity();
      if ((subelement_ = (reuseIdentities.has(elementIdentity) ? reuseIdentities.get(elementIdentity) : null))) {
        return subelement_;
      }
      const ifcClass = subelement.isA();
      if (!(["IfcOrganization", "IfcPerson"].includes(ifcClass as any))) throw new Error("AssertionError: ifc_class in (\u0027IfcOrganization\u0027, \u0027IfcPerson\u0027)");
      const attrName = ((ifcFile.schema() === "IFC2X3") ? "Id" : "Identification");
      const subelementId = subelement[attrName];
      if ((subelementId != null)) {
        const existingOrg = (Array.from<any>(ifcFile.byType(ifcClass)).filter((e: any) => (e[attrName] === subelementId))[0] ?? null);
        if ((existingOrg != null)) {
          reuseIdentities.set(elementIdentity, existingOrg);
          return existingOrg;
        }
      }
      return null;
    };

    if (element.isA("IfcProfileDef")) {
      const profileName = element.ProfileName;
      if ((profileName != null)) {
        const existingProfile = (Array.from<any>(ifcFile.byType("IfcProfileDef")).filter((e: any) => (e.ProfileName === profileName))[0] ?? null);
        if ((existingProfile != null)) {
          reuseIdentities.set(elementIdentity, existingProfile);
          return existingProfile;
        }
      }
    } else if (element.isA("IfcMaterial")) {
      const materialName = element.Name;
      const existingMaterial = (Array.from<any>(ifcFile.byType("IfcMaterial")).filter((e: any) => (e.Name === materialName))[0] ?? null);
      if ((existingMaterial != null)) {
        reuseIdentities.set(elementIdentity, existingMaterial);
        return existingMaterial;
      }
    } else if (MATERIAL_SETS.includes(ifcClass)) {
      const nameAttr = ((ifcClass === "IfcMaterialLayerSet") ? "LayerSetName" : "Name");
      const materialSetName = element[nameAttr];
      if ((materialSetName != null)) {
        for (const candidate of ifcFile.byType(ifcClass)) {
          if ((candidate[nameAttr] === materialSetName)) {
            if (this.materialSetsAreEqual(element, candidate)) {
              reuseIdentities.set(elementIdentity, candidate);
              return candidate;
            }
          }
        }
      }
    } else if (element.isA("IfcPresentationStyle")) {
      const styleName = element.Name;
      if ((styleName != null)) {
        const existingStyle = (Array.from<any>(ifcFile.byType(ifcClass)).filter((e: any) => (e.Name === styleName))[0] ?? null);
        if ((existingStyle != null)) {
          reuseIdentities.set(elementIdentity, existingStyle);
          return existingStyle;
        }
      }
    } else if ((ifcClass === "IfcApplication")) {
      const appId = element.ApplicationIdentifier;
      if ((appId != null)) {
        const existingApp = (Array.from<any>(ifcFile.byType("IfcApplication")).filter((e: any) => (e.ApplicationIdentifier === appId))[0] ?? null);
        if ((existingApp != null)) {
          reuseIdentities.set(elementIdentity, existingApp);
          return existingApp;
        }
      }
    } else if ((ifcClass === "IfcOrganization")) {
      existingOrg = getExistingElement_(element);
      if ((existingOrg != null)) {
        reuseIdentities.set(elementIdentity, existingOrg);
        return existingOrg;
      }
    } else if ((ifcClass === "IfcPerson")) {
      const existingPerson = getExistingElement_(element);
      if ((existingPerson != null)) {
        reuseIdentities.set(elementIdentity, existingPerson);
        return existingPerson;
      }
    } else if ((ifcClass === "IfcPersonAndOrganization")) {
      if (((person = getExistingElement_(element.ThePerson)) && (org = getExistingElement_(element.TheOrganization)))) {
        for (const pao of ifcFile.byType("IfcPersonAndOrganization")) {
          if (((pao.ThePerson === person) && (pao.TheOrganization === org))) {
            reuseIdentities.set(elementIdentity, pao);
            return pao;
          }
        }
      }
    }
    attrs = new Map<any, any>();
    const getFirstItem = (tuple_: any): any => {
      while ((Array.isArray(tuple_))) {
        tuple_ = tuple_[0];
      }
      return tuple_;
    };

    const isLengthMeasure = (attribute: any): boolean => {
      return (util_unit.isAttrType(attribute.typeOfAttribute(), "IfcLengthMeasure") != null);
    };

    const applyToArray = (arr: any, func: any): any => {
      if ((Array.isArray(arr))) {
        return (Array.from<any>(Array.from<any>(arr).map((sub: any) => (applyToArray(sub, func)))) as any);
      }
      return func(arr);
    };

    const fileAdd_ = ((x: any) => this.fileAdd(x, { conversionFactor }));
    const applyConversion = ((x: any) => (x * conversionFactor));
    for ([attrIndex, attrValue] of Array.from<any>(element.entries().map(([, v]) => v)).entries()) {
      if ((attrValue == null)) {
        continue;
      } else if ((attrValue instanceof ifcopenshell.EntityInstance)) {
        attrValue = fileAdd_(attrValue);
      } else if ((Array.isArray(attrValue))) {
        const firstItem = getFirstItem(attrValue);
        if ((firstItem instanceof ifcopenshell.EntityInstance)) {
          attrValue = applyToArray(attrValue, fileAdd_);
        } else if ((((typeof firstItem === "number" && Number.isInteger(firstItem)) || (typeof firstItem === "number" && !Number.isInteger(firstItem))) && !((typeof firstItem === "boolean")))) {
          attributes = getAttributes();
          if (isLengthMeasure(attributes[attrIndex])) {
            getConversionFactor();
            attrValue = applyToArray(attrValue, applyConversion);
          }
        }
      } else if ((typeof attrValue === "number")) {
        attributes = getAttributes();
        if (isLengthMeasure(attributes[attrIndex])) {
          attrValue *= getConversionFactor();
        }
      }
      attrs.set(attrIndex, attrValue);
    }
    const new_ = ifcFile.create(ifcClass);
    reuseIdentities.set(elementIdentity, new_);
    for ([attrIndex, attrValue] of [...attrs.entries()]) {
      new_.set(attrIndex, attrValue);
    }
    return new_;
  }

}
