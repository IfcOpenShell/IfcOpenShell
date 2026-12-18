// Transpiled from src/ifcopenshell-python/ifcopenshell/util/element.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as util_representation from "../util/representation.js";

export type MATERIAL_TYPE = "IfcMaterial" | "IfcMaterialConstituentSet" | "IfcMaterialLayerSet" | "IfcMaterialLayerSetUsage" | "IfcMaterialProfileSet" | "IfcMaterialProfileSetUsage" | "IfcMaterialList";

export type PrioritisedLayer = { priority: any; material: any; thickness: any; }; export const PrioritisedLayer = (priority: any, material: any, thickness: any): PrioritisedLayer => ({ priority, material, thickness });

export type PrioritisedProfile = { priority: any; material: any; profile: any; }; export const PrioritisedProfile = (priority: any, material: any, profile: any): PrioritisedProfile => ({ priority, material, profile });

export function getPset(element: ifcopenshell.EntityInstance, name: string, options: { prop?: string; psetsOnly?: boolean; qtosOnly?: boolean; shouldInherit?: boolean; verbose?: boolean; } = {}): any {
  let { prop = null, psetsOnly = false, qtosOnly = false, shouldInherit = true, verbose = false, } = options;
  let definition: any, definitions: any, isDefinedBy: any, isIfc2x3Material: any, pset: any;
  pset = null;
  let typePset = null;
  const ifcFile = element.file();
  const isIfc2x3 = (ifcFile.schema() === "IFC2X3");
  let isProfile = false;
  if (element.isA("IfcTypeObject")) {
    for (definition of (element.HasPropertySets ?? [])) {
      if ((definition.Name === name)) {
        pset = definition;
        break;
      }
    }
  } else if (((isIfc2x3Material = (isIfc2x3 && element.isA("IfcMaterial"))) || element.isA("IfcMaterialDefinition") || (isProfile = element.isA("IfcProfileDef")))) {
    if (isIfc2x3Material) {
      for (definition of ifcFile.byType("IfcExtendedMaterialProperties")) {
        if (((definition.Material === element) && (definition.Name === name))) {
          pset = definition;
          break;
        }
      }
    } else if ((isIfc2x3 && isProfile)) {
      
    } else {
      for (definition of (element.HasProperties ?? [])) {
        if ((definition.Name === name)) {
          pset = definition;
          break;
        }
      }
    }
  } else if (((isDefinedBy = ("IsDefinedBy" in Object(element) ? element["IsDefinedBy"] : null)) != null)) {
    if (shouldInherit) {
      const elementType = getType(element);
      if (elementType) {
        typePset = getPset(elementType, name, { prop, shouldInherit: false, verbose });
      }
    }
    for (const relationship of isDefinedBy) {
      if (relationship.isA("IfcRelDefinesByProperties")) {
        definition = relationship.RelatingPropertyDefinition;
        if (definition.isA("IfcPropertySetDefinitionSet")) {
          definitions = definition.wrappedValue;
        } else {
          definitions = [definition];
        }
        pset = (Array.from<any>(definitions).filter((d: any) => (d.Name === name))[0] ?? null);
        if (pset) {
          break;
        }
      }
    }
  }
  if (pset) {
    if ((psetsOnly && !(pset.isA("IfcPropertySet")) && !(pset.isA("IfcPreDefinedPropertySet")) && !((isIfc2x3 && pset.isA("IfcExtendedMaterialProperties"))))) {
      pset = null;
    } else if ((qtosOnly && !(pset.isA("IfcElementQuantity")))) {
      pset = null;
    }
  }
  if (((typePset != null) && !(prop))) {
    if ((psetsOnly || qtosOnly)) {
      const typePsetElement = element.file().byId(typePset["id"]);
      if ((psetsOnly && !(typePsetElement.isA("IfcPropertySet")) && !(typePsetElement.isA("IfcPreDefinedPropertySet")))) {
        typePset = null;
      } else if ((qtosOnly && !(typePsetElement.isA("IfcElementQuantity")))) {
        typePset = null;
      }
    }
  }
  if (((pset == null) && (typePset == null))) {
    return null;
  }
  if (!(prop)) {
    if ((typePset != null)) {
      const occurrencePset = getPropertyDefinition(pset, { verbose });
      if (Object.keys(occurrencePset ?? {}).length > 0) {
        Object.assign(typePset, occurrencePset);
      }
      return typePset;
    }
    return getPropertyDefinition(pset, { verbose });
  }
  const value = getPropertyDefinition(pset, { prop, verbose });
  if (((value == null) && (typePset != null))) {
    return typePset;
  }
  return value;
}

export function getPsets(element: ifcopenshell.EntityInstance, options: { psetsOnly?: any; qtosOnly?: any; shouldInherit?: any; verbose?: any; } = {}): { [key: string]: { [key: string]: any } } {
  let { psetsOnly = false, qtosOnly = false, shouldInherit = true, verbose = false, } = options;
  let definition: any, definitions: any, isDefinedBy: any, isIfc2x3Material: any;
  const ifcFile = element.file();
  const isIfc2x3 = (ifcFile.schema() === "IFC2X3");
  let psets: any = ({  });
  if (element.isA("IfcTypeObject")) {
    for (definition of (element.HasPropertySets ?? [])) {
      if ((psetsOnly && !(definition.isA("IfcPropertySet")) && !(definition.isA("IfcPreDefinedPropertySet")))) {
        continue;
      }
      if ((qtosOnly && !(definition.isA("IfcElementQuantity")))) {
        continue;
      }
      Object.assign((psets[definition.Name] ??= ({  })), getPropertyDefinition(definition, { verbose }));
    }
  } else if (((isIfc2x3Material = (isIfc2x3 && element.isA("IfcMaterial"))) || element.isA("IfcMaterialDefinition") || element.isA("IfcProfileDef"))) {
    if (isIfc2x3) {
      if (isIfc2x3Material) {
        definitions = ifcFile.byType("IfcExtendedMaterialProperties").filter((d: any) => (d.Material === element));
      } else {
        definitions = [];
      }
    } else {
      definitions = (("HasProperties" in Object(element) ? element["HasProperties"] : null) ?? []);
    }
    for (definition of definitions) {
      if (qtosOnly) {
        continue;
      }
      Object.assign((psets[definition.Name] ??= ({  })), getPropertyDefinition(definition, { verbose }));
    }
  } else if (((isDefinedBy = ("IsDefinedBy" in Object(element) ? element["IsDefinedBy"] : null)) != null)) {
    if (shouldInherit) {
      const elementType = getType(element);
      if (elementType) {
        psets = getPsets(elementType, { psetsOnly, qtosOnly, shouldInherit: false, verbose });
      }
    }
    for (const relationship of isDefinedBy) {
      if (relationship.isA("IfcRelDefinesByProperties")) {
        definition = relationship.RelatingPropertyDefinition;
        if (definition.isA("IfcPropertySetDefinitionSet")) {
          definitions = definition.wrappedValue;
        } else {
          definitions = [definition];
        }
        for (definition of definitions) {
          if ((psetsOnly && !(definition.isA("IfcPropertySet")) && !(definition.isA("IfcPreDefinedPropertySet")))) {
            continue;
          }
          if ((qtosOnly && !(definition.isA("IfcElementQuantity")))) {
            continue;
          }
          Object.assign((psets[definition.Name] ??= ({  })), getPropertyDefinition(definition, { verbose }));
        }
      }
    }
  }
  return psets;
}

export function getPropertyDefinition(definition: ifcopenshell.EntityInstance | null, options: { prop?: string; verbose?: any; } = {}): any {
  let { prop = null, verbose = false, } = options;
  let v: any;
  if (!(definition)) {
    return null;
  }
  const ifcClass = definition.isA();
  if (prop) {
    if ((ifcClass === "IfcElementQuantity")) {
      return getQuantity(definition.Quantities, prop, { verbose });
    } else if ((ifcClass === "IfcPropertySet")) {
      return getProperty(definition.HasProperties, prop, { verbose });
    } else if (((ifcClass === "IfcMaterialProperties") || (ifcClass === "IfcProfileProperties"))) {
      return getProperty(definition.Properties, prop, { verbose });
    } else if ((ifcClass === "IfcExtendedMaterialProperties")) {
      return getProperty(definition.ExtendedProperties, prop, { verbose });
    } else {
      for (const i of Array.from({length: definition.attributes().length - 4}, (_, i) => 4 + i)) {
        if ((definition.attributeName(i) === prop)) {
          if (((v = definition[i]) != null)) {
            return v;
          }
        }
      }
    }
    return null;
  }
  const props: any = ({  });
  if ((ifcClass === "IfcElementQuantity")) {
    Object.assign(props, getQuantities((definition.get(5) as any), { verbose }));
  } else if ((ifcClass === "IfcPropertySet")) {
    Object.assign(props, getProperties((definition.get(4) as any), { verbose }));
  } else if (((ifcClass === "IfcMaterialProperties") || (ifcClass === "IfcProfileProperties"))) {
    Object.assign(props, getProperties((definition.get(2) as any), { verbose }));
  } else if ((ifcClass === "IfcExtendedMaterialProperties")) {
    Object.assign(props, getProperties((definition.get(1) as any), { verbose }));
  } else {
    for (const propI of Array.from({length: definition.attributes().length - 4}, (_, i) => 4 + i)) {
      if (((v = definition[propI]) != null)) {
        props[definition.attributeName(propI)] = v;
      }
    }
  }
  props["id"] = definition.id();
  return props;
}

export function getQuantity(quantities: Array<ifcopenshell.EntityInstance>, name: string, options: { verbose?: any; } = {}): any {
  let { verbose = false, } = options;
  let result: any;
  for (const quantity of (quantities ?? [])) {
    if (((quantity.get(0) as any) !== name)) {
      continue;
    }
    if (quantity.isA("IfcPhysicalSimpleQuantity")) {
      result = (quantity.get(3) as any);
    } else if (quantity.isA("IfcPhysicalComplexQuantity")) {
      const data = Object.fromEntries(Array.from<any>(Object.entries<any>(quantity.getInfo())).filter(([k, v]: any) => ((v != null) && (k !== "Name"))).map(([k, v]: any) => [k, v]));
      data["properties"] = getQuantities(quantity.HasQuantities, { verbose });
      delete data["HasQuantities"];
      result = data;
    } else {
      if (!(false)) throw new Error(String(quantity));
    }
    if (verbose) {
      result = ({ "id": quantity.id(), "class": quantity.isA(), "value": result });
    }
    return result;
  }
  return null;
}

export function getQuantities(quantities: Array<ifcopenshell.EntityInstance>, options: { verbose?: any; } = {}): any {
  let { verbose = false, } = options;
  const results: any = ({  });
  for (const quantity of (quantities ?? [])) {
    const quantityName = (quantity.get(0) as any);
    if (quantity.isA("IfcPhysicalSimpleQuantity")) {
      results[quantityName] = (quantity.get(3) as any);
      if (verbose) {
        results[quantityName] = ({ "id": quantity.id(), "class": quantity.isA(), "value": results[quantityName] });
      }
    } else if (quantity.isA("IfcPhysicalComplexQuantity")) {
      const data = Object.fromEntries(Array.from<any>(Object.entries<any>(quantity.getInfo())).filter(([k, v]: any) => ((v != null) && (k !== "Name"))).map(([k, v]: any) => [k, v]));
      data["properties"] = getQuantities(quantity.HasQuantities, { verbose });
      delete data["HasQuantities"];
      results[quantityName] = data;
      if (verbose) {
        results[quantityName] = ({ "id": data["id"], "class": data["type"], "value": results[quantityName] });
      }
    }
  }
  return results;
}

export function getProperty(properties: Array<ifcopenshell.EntityInstance>, name: string, options: { verbose?: any; } = {}): any {
  let { verbose = false, } = options;
  let data: any, result: any, v: any, values: any;
  for (const prop of (properties ?? [])) {
    if ((prop.Name !== name)) {
      continue;
    }
    let isSingleValue = false;
    let resultType = null;
    if (prop.isA("IfcPropertySingleValue")) {
      result = ((v = (prop.get(2) as any)) ? v.wrappedValue : null);
      resultType = (v ? v.isA() : null);
      isSingleValue = true;
    } else if (prop.isA("IfcPropertyEnumeratedValue")) {
      result = ((values = (prop.get(2) as any)) ? Array.from<any>(values).map((v: any) => (v.wrappedValue)) : null);
    } else if (prop.isA("IfcPropertyListValue")) {
      result = ((values = (prop.get(2) as any)) ? Array.from<any>(values).map((v: any) => (v.wrappedValue)) : null);
    } else if (prop.isA("IfcPropertyBoundedValue")) {
      data = prop.getInfo();
      delete data["Unit"];
      result = data;
    } else if (prop.isA("IfcPropertyTableValue")) {
      result = prop.getInfo();
    } else if (prop.isA("IfcComplexProperty")) {
      data = Object.fromEntries(Array.from<any>(Object.entries<any>(prop.getInfo())).filter(([k, v]: any) => ((v != null) && (k !== "Name"))).map(([k, v]: any) => [k, v]));
      data["properties"] = getProperties(prop.HasProperties, { verbose });
      delete data["HasProperties"];
      result = data;
    } else {
      if (!(false)) throw new Error(String(prop));
    }
    if (verbose) {
      result = ({ "id": prop.id(), "class": prop.isA(), "value": result });
      if (isSingleValue) {
        result["value_type"] = resultType;
      }
    }
    return result;
  }
  return null;
}

export function getProperties(properties: Array<ifcopenshell.EntityInstance>, options: { verbose?: any; } = {}): any {
  let { verbose = false, } = options;
  let data: any, v: any, values: any;
  const results: any = ({  });
  for (const prop of (properties ?? [])) {
    const ifcClass = prop.isA();
    const propName = (prop.get(0) as any);
    if ((ifcClass === "IfcPropertySingleValue")) {
      results[propName] = ((v = (prop.get(2) as any)) ? v.wrappedValue : null);
      if (verbose) {
        results[propName] = ({ "id": prop.id(), "class": prop.isA(), "value": results[propName], "value_type": (v ? v.isA() : null) });
      }
    } else if ((ifcClass === "IfcPropertyEnumeratedValue")) {
      results[propName] = ((values = (prop.get(2) as any)) ? Array.from<any>(values).map((v: any) => (v.wrappedValue)) : null);
      if (verbose) {
        results[propName] = ({ "id": prop.id(), "class": prop.isA(), "value": results[propName] });
      }
    } else if ((ifcClass === "IfcPropertyListValue")) {
      results[propName] = ((values = (prop.get(2) as any)) ? Array.from<any>(values).map((v: any) => (v.wrappedValue)) : null);
      if (verbose) {
        results[propName] = ({ "id": prop.id(), "class": prop.isA(), "value": results[propName] });
      }
    } else if ((ifcClass === "IfcPropertyBoundedValue")) {
      data = prop.getInfo();
      delete data["Unit"];
      results[propName] = data;
      if (verbose) {
        results[propName] = ({ "id": data["id"], "class": data["type"], "value": results[propName] });
      }
    } else if ((ifcClass === "IfcPropertyTableValue")) {
      data = prop.getInfo();
      results[propName] = data;
      if (verbose) {
        results[propName] = ({ "id": data["id"], "class": data["type"], "value": results[propName] });
      }
    } else if ((ifcClass === "IfcComplexProperty")) {
      data = Object.fromEntries(Array.from<any>(Object.entries<any>(prop.getInfo())).filter(([k, v]: any) => ((v != null) && (k !== "Name"))).map(([k, v]: any) => [k, v]));
      data["properties"] = getProperties(prop.HasProperties, { verbose });
      delete data["HasProperties"];
      results[propName] = data;
      if (verbose) {
        results[propName] = ({ "id": data["id"], "class": data["type"], "value": results[propName] });
      }
    }
  }
  return results;
}

export function getElementsByPset(pset: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  const isIfc2x3 = (pset.file().schema() === "IFC2X3");
  const elements = new Set<any>();
  if ((pset.isA("IfcPropertySet") || pset.isA("IfcPreDefinedPropertySet") || pset.isA("IfcElementQuantity"))) {
    const rels = (isIfc2x3 ? pset.PropertyDefinitionOf : pset.DefinesOccurrence);
    for (const rel of rels) {
      rel.RelatedObjects.forEach((v: any) => elements.add(v));
    }
    for (const elementType of pset.DefinesType) {
      elements.add(elementType);
    }
  } else if (pset.isA("IfcProfileProperties")) {
    elements.add(pset.ProfileDefinition);
  } else if (pset.isA("IfcMaterialProperties")) {
    elements.add(pset.Material);
  } else {
    throw new Error(`Unexpected pset type: '${pset.isA()}' (${pset}).`);
  }
  return elements;
}

export function getElementMassDensity(element: ifcopenshell.EntityInstance): number | null {
  let materialMassDensity: any;
  const material = getMaterial(element);
  if ((material == null)) {
    return null;
  }
  if ((material.isA("IfcMaterialLayerSet") || material.isA("IfcMaterialProfileSet") || material.isA("IfcMaterialConstituentSet"))) {
    return null;
  }
  if (material.isA("IfcMaterial")) {
    materialMassDensity = getPset(material, "Pset_MaterialCommon", { prop: "MassDensity" });
    return materialMassDensity;
  }
  if (material.isA("IfcMaterialLayerSetUsage")) {
    const materialLayers = material.ForLayerSet.MaterialLayers;
    const densities = [];
    const thicknesses = [];
    let objMassDensity = 0;
    for (const materialLayer of materialLayers) {
      materialMassDensity = getPset(materialLayer.Material, "Pset_MaterialCommon", { prop: "MassDensity" });
      if ((materialMassDensity == null)) {
        return null;
      }
      densities.push(materialMassDensity);
      const thickness = materialLayer.LayerThickness;
      thicknesses.push(thickness);
      objMassDensity = (objMassDensity + (materialMassDensity * thickness));
    }
    const totalThickness = Array.from<any>(thicknesses).reduce((a: any, b: any) => a + b, 0);
    objMassDensity = (objMassDensity / totalThickness);
    return objMassDensity;
  }
  if (material.isA("IfcMaterialProfileSetUsage")) {
    const materialProfiles = material.ForProfileSet.MaterialProfiles;
    if ((materialProfiles.length === 1)) {
      materialMassDensity = getPset(materialProfiles[0].Material, "Pset_MaterialCommon", { prop: "MassDensity" });
      return materialMassDensity;
    } else {
      return null;
    }
  }
  return null;
}

export function getPredefinedType(element: ifcopenshell.EntityInstance): string | null {
  let elementType: any, predefinedType: any;
  if ((elementType = getType(element))) {
    predefinedType = ("PredefinedType" in Object(elementType) ? elementType["PredefinedType"] : null);
    if (((predefinedType === "USERDEFINED") || !(predefinedType))) {
      predefinedType = ("ElementType" in Object(elementType) ? elementType["ElementType"] : undefined);
      if ((predefinedType === undefined)) {
        predefinedType = ("ProcessType" in Object(elementType) ? elementType["ProcessType"] : null);
      }
    }
    if ((predefinedType && (predefinedType !== "NOTDEFINED"))) {
      return predefinedType;
    }
  }
  predefinedType = ("PredefinedType" in Object(element) ? element["PredefinedType"] : null);
  if (((predefinedType === "USERDEFINED") || !(predefinedType))) {
    predefinedType = ("ObjectType" in Object(element) ? element["ObjectType"] : null);
  }
  return predefinedType;
}

export function isUserdefinedType(element: ifcopenshell.EntityInstance): boolean {
  let elementType: any, predefinedType: any;
  if ((elementType = getType(element))) {
    predefinedType = ("PredefinedType" in Object(elementType) ? elementType["PredefinedType"] : null);
    if ((predefinedType === "USERDEFINED")) {
      return true;
    } else if (!(predefinedType)) {
      predefinedType = ("ElementType" in Object(elementType) ? elementType["ElementType"] : undefined);
      if ((predefinedType === undefined)) {
        predefinedType = ("ProcessType" in Object(elementType) ? elementType["ProcessType"] : null);
      }
      if (predefinedType) {
        return true;
      }
    }
    if ((predefinedType && (predefinedType !== "NOTDEFINED"))) {
      return false;
    }
  }
  predefinedType = ("PredefinedType" in Object(element) ? element["PredefinedType"] : null);
  if ((predefinedType === "USERDEFINED")) {
    return true;
  } else if (!(predefinedType)) {
    return Boolean(("ObjectType" in Object(element) ? element["ObjectType"] : null));
  }
  return false;
}

export function getType(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let isDefinedBy: any, isTypedBy: any;
  if (element.isA("IfcTypeObject")) {
    return element;
  }
  const schema = element.file().schema();
  if ((schema !== "IFC2X3")) {
    if ((isTypedBy = ("IsTypedBy" in Object(element) ? element["IsTypedBy"] : []))?.length > 0) {
      return isTypedBy[0].RelatingType;
    }
    return null;
  }
  if ((isDefinedBy = ("IsDefinedBy" in Object(element) ? element["IsDefinedBy"] : []))?.length > 0) {
    for (const relationship of isDefinedBy) {
      if (relationship.isA("IfcRelDefinesByType")) {
        return relationship.RelatingType;
      }
    }
  }
  return null;
}

export function getTypes(type: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let objectTypeOf: any, types: any;
  if ((type.file().schema() === "IFC2X3")) {
    if ((objectTypeOf = ("ObjectTypeOf" in Object(type) ? type["ObjectTypeOf"] : []))?.length > 0) {
      return objectTypeOf[0].RelatedObjects;
    }
  } else if ((types = ("Types" in Object(type) ? type["Types"] : []))?.length > 0) {
    return types[0].RelatedObjects;
  }
  return [];
}

export function getShapeAspects(element: ifcopenshell.EntityInstance, options: { shouldInherit?: boolean; } = {}): Array<ifcopenshell.EntityInstance> {
  let { shouldInherit = true, } = options;
  let elementType: any, representation: any, shapeAspects: any;
  if (((representation = ("Representation" in Object(element) ? element["Representation"] : undefined)) !== undefined)) {
    shapeAspects = [];
    if ((shouldInherit && (elementType = getType(element)))) {
      shapeAspects.push(...(getShapeAspects(elementType) as any));
    }
    shapeAspects.push(...(representation.HasShapeAspects as any));
    return shapeAspects;
  }
  if ((element.file().schema() === "IFC2X3")) {
    return [];
  }
  shapeAspects = [];
  for (const representationMap of (element.RepresentationMaps ?? [])) {
    shapeAspects.push(...representationMap.HasShapeAspects);
  }
  return shapeAspects;
}

export function getMaterial(element: ifcopenshell.EntityInstance, options: { shouldSkipUsage?: any; shouldInherit?: any; } = {}): ifcopenshell.EntityInstance | null {
  let { shouldSkipUsage = false, shouldInherit = true, } = options;
  let hasAssociations: any;
  if (((t: any) => !(t) ? t : hasAssociations)(((hasAssociations = ("HasAssociations" in Object(element) ? element["HasAssociations"] : null)) != null))?.length > 0) {
    for (const relationship of hasAssociations) {
      if (relationship.isA("IfcRelAssociatesMaterial")) {
        if (shouldSkipUsage) {
          const relatingMaterial = relationship.RelatingMaterial;
          if (relatingMaterial.isA("IfcMaterialLayerSetUsage")) {
            return relatingMaterial.ForLayerSet;
          } else if (relatingMaterial.isA("IfcMaterialProfileSetUsage")) {
            return relatingMaterial.ForProfileSet;
          }
        }
        return relationship.RelatingMaterial;
      }
    }
  }
  if (shouldInherit) {
    const relatingType = getType(element);
    if (((t: any) => !(t) ? t : (hasAssociations = ("HasAssociations" in Object(relatingType) ? relatingType["HasAssociations"] : null)))((relatingType !== element))?.length > 0) {
      return getMaterial(relatingType, { shouldSkipUsage });
    }
  }
  return null;
}

export function getMaterials(element: ifcopenshell.EntityInstance, options: { shouldInherit?: boolean; } = {}): Array<ifcopenshell.EntityInstance> {
  let { shouldInherit = true, } = options;
  const material = getMaterial(element, { shouldSkipUsage: true, shouldInherit });
  if (!(material)) {
    return [];
  } else if (material.isA("IfcMaterial")) {
    return [material];
  } else if (material.isA("IfcMaterialLayerSet")) {
    return material.MaterialLayers.map((l: any) => (l.Material));
  } else if (material.isA("IfcMaterialProfileSet")) {
    return material.MaterialProfiles.map((p: any) => (p.Material));
  } else if (material.isA("IfcMaterialConstituentSet")) {
    return material.MaterialConstituents.map((c: any) => (c.Material));
  } else if (material.isA("IfcMaterialList")) {
    return Array.from<any>(material.Materials);
  } else {
    if (!(false)) throw new Error(`Unexpected material type: ${material.isA()}`);
  }
  return null;
}

export function getStyles(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let item: any, representation: any;
  const styles = [];
  const materials = getMaterials(element);
  for (const material of materials) {
    for (const materialDefinitionRepresentation of (material.HasRepresentation ?? [])) {
      for (representation of materialDefinitionRepresentation.Representations) {
        for (item of representation.Items) {
          styles.push(...(item.Styles.filter((s: any) => s.isA("IfcSurfaceStyle")) as any));
        }
      }
    }
  }
  const body = util_representation.getRepresentation(element, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
  if (!(body)) {
    return styles;
  }
  for (representation of [body]) {
    const queue = Array.from<any>(representation.Items);
    while (queue.length > 0) {
      item = queue.pop();
      if (item.isA("IfcMappedItem")) {
        queue.push(...(item.MappingSource.MappedRepresentation.Items as any));
      }
      if (item.isA("IfcBooleanResult")) {
        queue.push(item.FirstOperand);
        queue.push(item.SecondOperand);
      }
      if (item.StyledByItem.length > 0) {
        styles.push(...(item.StyledByItem[0].Styles.filter((s: any) => s.isA("IfcSurfaceStyle")) as any));
      }
    }
  }
  return styles;
}

export function getElementsByMaterial(ifcFile: ifcopenshell.File | null, material: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  let materialSet: any;
  if (!(ifcFile)) {
    ifcFile = material.file();
  }
  const results = new Set<any>();
  for (const inverse of ifcFile.getInverse(material)) {
    if (inverse.isA("IfcRelAssociatesMaterial")) {
      (inverse.RelatedObjects ?? []).forEach((v: any) => results.add(v));
    } else if (inverse.isA("IfcMaterialLayer")) {
      for (materialSet of inverse.ToMaterialLayerSet) {
        getElementsByMaterial(ifcFile, materialSet).forEach((v: any) => results.add(v));
      }
    } else if (inverse.isA("IfcMaterialProfile")) {
      for (materialSet of inverse.ToMaterialProfileSet) {
        getElementsByMaterial(ifcFile, materialSet).forEach((v: any) => results.add(v));
      }
    } else if (inverse.isA("IfcMaterialConstituent")) {
      for (materialSet of inverse.ToMaterialConstituentSet) {
        getElementsByMaterial(ifcFile, materialSet).forEach((v: any) => results.add(v));
      }
    } else if (inverse.isA("IfcMaterialLayerSetUsage")) {
      getElementsByMaterial(ifcFile, inverse).forEach((v: any) => results.add(v));
    } else if (inverse.isA("IfcMaterialProfileSetUsage")) {
      getElementsByMaterial(ifcFile, inverse).forEach((v: any) => results.add(v));
    } else if (inverse.isA("IfcMaterialList")) {
      getElementsByMaterial(ifcFile, inverse).forEach((v: any) => results.add(v));
    }
  }
  return results;
}

export function getElementsByStyle(ifcFile: ifcopenshell.File | null, style: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  let geometryItem: any;
  if (!(ifcFile)) {
    ifcFile = style.file();
  }
  const results = new Set<any>();
  const inverses = Array.from<any>(ifcFile.getInverse(style));
  while (inverses.length > 0) {
    const inverse = inverses.pop();
    const inverseClass = inverse.isA();
    if (["IfcPresentationStyleAssignment", "IfcFillAreaStyleHatching", "IfcFillAreaStyle", "IfcFillAreaStyleTiles"].includes(inverseClass as any)) {
      inverses.push(...(ifcFile.getInverse(inverse) as any));
      continue;
    }
    if (!(inverse.isA("IfcStyledItem"))) {
      continue;
    }
    if ((geometryItem = inverse.Item)) {
      for (const inverse_ of ifcFile.getInverse(geometryItem)) {
        if (inverse_.isA("IfcShapeRepresentation")) {
          getElementsByRepresentation(ifcFile, inverse_).forEach((v: any) => results.add(v));
        }
      }
      inverses.push(...(ifcFile.getInverse(inverse) as any));
    } else {
      const styledReps = Array.from<any>(ifcFile.getInverse(inverse)).filter((i: any) => i.isA("IfcStyledRepresentation"));
      for (const styledRep of styledReps) {
        for (const materialDefRep of styledRep.OfProductRepresentation) {
          getElementsByMaterial(ifcFile, materialDefRep.RepresentedMaterial).forEach((v: any) => results.add(v));
        }
      }
    }
  }
  return results;
}

export function getElementsByRepresentation(ifcFile: ifcopenshell.File | null, representation: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  if (!(ifcFile)) {
    ifcFile = representation.file();
  }
  const results = new Set<any>();
  representation.OfProductRepresentation.map((pr: any) => (pr.ShapeOfProduct.forEach((v: any) => results.add(v))));
  for (const repMap of representation.RepresentationMap) {
    for (const inverse of ifcFile.getInverse(repMap)) {
      if (inverse.isA("IfcTypeProduct")) {
        results.add(inverse);
      } else if (inverse.isA("IfcMappedItem")) {
        Array.from<any>(ifcFile.getInverse(inverse)).filter((rep: any) => rep.isA("IfcShapeRepresentation")).map((rep: any) => (getElementsByRepresentation(ifcFile, rep).forEach((v: any) => results.add(v))));
      }
    }
  }
  return results;
}

export function getElementsByProfile(profile: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  let processed: any, representations: any;
  const ifcFile = profile.file();
  const queue = new Set<any>(ifcFile.getInverse(profile));
  processed = new Set<any>();
  representations = new Set<any>();
  while ((queue?.size ?? 0) > 0) {
    const item = ((s: Set<any>) => { const [v] = s; s.delete(v); return v; })(queue);
    if (item.isA("IfcRepresentationItem")) {
      Array.from<any>(ifcFile.getInverse(item)).filter((i: any) => !processed.has(i)).forEach((v: any) => queue.add(v));
    } else if (item.isA("IfcShapeRepresentation")) {
      representations.add(item);
    } else {
      
    }
    processed.add(item);
  }
  const elements = new Set<any>();
  for (const representation of representations) {
    getElementsByRepresentation(ifcFile, representation).forEach((v: any) => elements.add(v));
  }
  return elements;
}

export function getElementsByLayer(ifcFile: ifcopenshell.File | null, layer: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  if (!(ifcFile)) {
    ifcFile = layer.file();
  }
  const results = new Set<any>();
  for (const item of (layer.AssignedItems ?? [])) {
    if (item.isA("IfcShapeRepresentation")) {
      getElementsByRepresentation(ifcFile, item).forEach((v: any) => results.add(v));
    } else if (item.isA("IfcRepresentationItem")) {
      for (const inverse of ifcFile.getInverse(item)) {
        if (inverse.isA("IfcShapeRepresentation")) {
          getElementsByRepresentation(ifcFile, inverse).forEach((v: any) => results.add(v));
        }
      }
    }
  }
  return results;
}

export function getLayers(ifcFile: ifcopenshell.File | null, element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let representation: any, representationMaps: any;
  if (!(ifcFile)) {
    ifcFile = element.file();
  }
  const layers = [];
  let representations = [];
  if ((representation = ("Representation" in Object(element) ? element["Representation"] : null))) {
    representations = [representation];
  } else if ((representationMaps = ("RepresentationMaps" in Object(element) ? element["RepresentationMaps"] : null))?.length > 0) {
    representations = representationMaps;
  }
  for (representation of representations) {
    for (const subelement of ifcFile.traverse(representation, -1)) {
      if (subelement.isA("IfcShapeRepresentation")) {
        layers.push(...((subelement.LayerAssignments ?? []) as any));
      } else if (subelement.isA("IfcGeometricRepresentationItem")) {
        if ((ifcFile.schema() === "IFC2X3")) {
          layers.push(...((subelement.LayerAssignments ?? []) as any));
        } else {
          layers.push(...((subelement.LayerAssignment ?? []) as any));
        }
      }
    }
  }
  return layers;
}

export function getContainer(element: ifcopenshell.EntityInstance, options: { shouldGetDirect?: boolean; ifcClass?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { shouldGetDirect = false, ifcClass = null, } = options;
  let containedInStructure: any, container: any, parent: any;
  if (shouldGetDirect) {
    if (((t: any) => !(t) ? t : containedInStructure)(((containedInStructure = ("ContainedInStructure" in Object(element) ? element["ContainedInStructure"] : null)) != null))?.length > 0) {
      container = containedInStructure[0].RelatingStructure;
      if (!(ifcClass)) {
        return container;
      }
      if (container.isA(ifcClass)) {
        return container;
      }
    }
  } else if ((containedInStructure = ("ContainedInStructure" in Object(element) ? element["ContainedInStructure"] : null))?.length > 0) {
    container = containedInStructure[0].RelatingStructure;
    if (!(ifcClass)) {
      return container;
    }
    while (container) {
      if (container.isA(ifcClass)) {
        return container;
      }
      container = getAggregate(container);
    }
  } else if ((parent = getParent(element))) {
    return getContainer(parent, { shouldGetDirect, ifcClass });
  }
  return null;
}

export function getReferencedStructures(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return ("ReferencedInStructures" in Object(element) ? element["ReferencedInStructures"] : []).map((r: any) => (r.RelatingStructure));
}

export function getStructureReferencedElements(structure: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  const referenced = new Set<any>();
  for (const rel of structure.ReferencesElements) {
    rel.RelatedElements.forEach((v: any) => referenced.add(v));
  }
  return referenced;
}

export function getDecomposition(element: ifcopenshell.EntityInstance, options: { isRecursive?: any; } = {}): Set<ifcopenshell.EntityInstance> {
  let { isRecursive = true, } = options;
  let rel: any, related: any;
  const queue = [element];
  const results = new Set<any>();
  while (queue.length > 0) {
    element = queue.pop();
    for (rel of ("ContainsElements" in Object(element) ? element["ContainsElements"] : [])) {
      related = rel.RelatedElements;
      queue.push(...(related as any));
      related.forEach((v: any) => results.add(v));
    }
    for (rel of ("IsDecomposedBy" in Object(element) ? element["IsDecomposedBy"] : [])) {
      related = rel.RelatedObjects;
      queue.push(...(related as any));
      related.forEach((v: any) => results.add(v));
    }
    for (rel of ("HasOpenings" in Object(element) ? element["HasOpenings"] : [])) {
      related = rel.RelatedOpeningElement;
      queue.push(related);
      results.add(related);
    }
    for (rel of ("HasFillings" in Object(element) ? element["HasFillings"] : [])) {
      related = rel.RelatedBuildingElement;
      queue.push(related);
      results.add(related);
    }
    for (rel of ("IsNestedBy" in Object(element) ? element["IsNestedBy"] : [])) {
      related = rel.RelatedObjects;
      queue.push(...(related as any));
      related.forEach((v: any) => results.add(v));
    }
    for (rel of ("HasSurfaceFeatures" in Object(element) ? element["HasSurfaceFeatures"] : [])) {
      related = rel.RelatedSurfaceFeatures;
      queue.push(...(related as any));
      related.forEach((v: any) => results.add(v));
    }
    if (!(isRecursive)) {
      break;
    }
  }
  return results;
}

export function getGroupedBy(element: ifcopenshell.EntityInstance, options: { isRecursive?: boolean; } = {}): Array<ifcopenshell.EntityInstance> {
  let { isRecursive = true, } = options;
  const queue = [element];
  const results = [];
  while (queue.length > 0) {
    element = queue.pop();
    for (const rel of ("IsGroupedBy" in Object(element) ? element["IsGroupedBy"] : [])) {
      const relatedObjects = rel.RelatedObjects;
      queue.push(...(relatedObjects as any));
      results.push(...(relatedObjects as any));
    }
    if (!(isRecursive)) {
      break;
    }
  }
  return results;
}

export function getGroups(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const groups = [];
  for (const rel of element.HasAssignments) {
    if (rel.isA("IfcRelAssignsToGroup")) {
      groups.push(rel.RelatingGroup);
    }
  }
  return groups;
}

export function getControls(element: ifcopenshell.EntityInstance): any[] {
  const yielded: any[] = [];
  for (const rel of element.HasAssignments) {
    if (rel.isA("IfcRelAssignsToControl")) {
      yielded.push(rel.RelatingControl);
    }
  }
  return yielded;
}

export function getParent(element: ifcopenshell.EntityInstance, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { ifcClass = null, } = options;
  let parent = (getContainer(element, { shouldGetDirect: true }) || getAggregate(element) || getNest(element) || getFilledVoid(element) || getVoidedElement(element) || getAdheredElement(element));
  if (!(ifcClass)) {
    return parent;
  }
  while (parent) {
    if (parent.isA(ifcClass)) {
      return parent;
    }
    parent = getParent(parent);
  }
  return null;
}

export function getFilledVoid(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let rel: any;
  if ((rel = ("FillsVoids" in Object(element) ? element["FillsVoids"] : null))?.length > 0) {
    return rel[0].RelatingOpeningElement;
  }
  return null;
}

export function getVoidedElement(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let rel: any;
  if ((rel = ("VoidsElements" in Object(element) ? element["VoidsElements"] : null))?.length > 0) {
    return rel[0].RelatingBuildingElement;
  }
  return null;
}

export function getAdheredElement(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let rel: any;
  if ((rel = ("AdheresToElement" in Object(element) ? element["AdheresToElement"] : null))?.length > 0) {
    return rel[0].RelatingElement;
  }
  return null;
}

export function getAggregate(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let decomposes: any, rel: any;
  if (!((decomposes = ("Decomposes" in Object(element) ? element["Decomposes"] : null))?.length > 0)) {
    return null;
  }
  const isIfc2x3 = (element.file().schema() === "IFC2X3");
  rel = decomposes[0];
  if ((isIfc2x3 && !(rel.isA("IfcRelAggregates")))) {
    return null;
  }
  return rel.RelatingObject;
}

export function getNest(element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let decomposes: any, nests: any;
  const isIfc2x3 = (element.file().schema() === "IFC2X3");
  if (isIfc2x3) {
    if (!((decomposes = ("Decomposes" in Object(element) ? element["Decomposes"] : null))?.length > 0)) {
      return null;
    }
    if (decomposes[0].isA("IfcRelNests")) {
      return decomposes[0].RelatingObject;
    }
  } else if ((nests = ("Nests" in Object(element) ? element["Nests"] : null))?.length > 0) {
    return nests[0].RelatingObject;
  }
  return null;
}

export function getParts(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let isDecomposedBy: any, objects: any;
  objects = [];
  const isNotIfc2x3 = (element.file().schema() !== "IFC2X3");
  if ((isDecomposedBy = ("IsDecomposedBy" in Object(element) ? element["IsDecomposedBy"] : []))?.length > 0) {
    for (const rel of isDecomposedBy) {
      if ((isNotIfc2x3 || rel.isA("IfcRelAggregates"))) {
        objects.push(...(rel.RelatedObjects as any));
      }
    }
  }
  return objects;
}

export function getContained(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let containsElements: any, objects: any;
  objects = [];
  if ((containsElements = ("ContainsElements" in Object(element) ? element["ContainsElements"] : []))?.length > 0) {
    for (const rel of containsElements) {
      objects.push(...(rel.RelatedElements as any));
    }
  }
  return objects;
}

export function getSurfaceFeatures(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let hasSurfaceFeatures: any, objects: any;
  objects = [];
  if ((hasSurfaceFeatures = ("HasSurfaceFeatures" in Object(element) ? element["HasSurfaceFeatures"] : []))?.length > 0) {
    for (const rel of hasSurfaceFeatures) {
      objects.push(...(rel.RelatedSurfaceFeatures as any));
    }
  }
  return objects;
}

export function getComponents(element: ifcopenshell.EntityInstance, options: { includePorts?: boolean; } = {}): Array<ifcopenshell.EntityInstance> {
  let { includePorts = false, } = options;
  let isDecomposedBy: any, isNestedBy: any, objects: any, rel: any;
  objects = [];
  const isIfc2x3 = (element.file().schema() === "IFC2X3");
  if (isIfc2x3) {
    if ((isDecomposedBy = ("IsDecomposedBy" in Object(element) ? element["IsDecomposedBy"] : []))?.length > 0) {
      for (rel of isDecomposedBy) {
        if (rel.isA("IfcRelNests")) {
          objects.push(...(rel.RelatedObjects as any));
        }
      }
    }
  } else if ((isNestedBy = ("IsNestedBy" in Object(element) ? element["IsNestedBy"] : null))?.length > 0) {
    for (rel of isNestedBy) {
      objects.push(...(rel.RelatedObjects as any));
    }
  }
  if (includePorts) {
    return objects;
  }
  return objects.filter((e: any) => !(e.isA("IfcPort")));
}

export type ReferenceData = { inverse_attribute: any; rel_class: any; relating_element_attribute: any; }; export const ReferenceData = (inverseAttribute: any, relClass: any, relatingElementAttribute: any): ReferenceData => ({ inverse_attribute: inverseAttribute, rel_class: relClass, relating_element_attribute: relatingElementAttribute });

export const REFERENCE_TYPES: { [key: string]: ReferenceData } = ({ "IfcClassificationReference": ReferenceData("ClassificationRefForObjects", "IfcRelAssociatesClassification", "RelatingClassification"), "IfcDocumentReference": ReferenceData("DocumentRefForObjects", "IfcRelAssociatesDocument", "RelatingDocument"), "IfcLibraryReference": ReferenceData("LibraryRefForObjects", "IfcRelAssociatesLibrary", "RelatingLibrary"), "IfcClassification": ReferenceData("ClassificationForObjects", "IfcRelAssociatesClassification", "RelatingClassification"), "IfcDocumentInformation": ReferenceData("DocumentInfoForObjects", "IfcRelAssociatesDocument", "RelatingDocument"), "IfcLibraryInformation": ReferenceData("LibraryInfoForObjects", "IfcRelAssociatesLibrary", "RelatingLibrary") });

export function getReferencedElements(reference: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  let referenceData: any, rel: any, relatedObjects: any;
  relatedObjects = new Set<any>();
  const ifcFile = reference.file();
  const ifcClass = reference.isA();
  if ((ifcFile.schema() === "IFC2X3")) {
    referenceData = (REFERENCE_TYPES[ifcClass] ?? null);
    if (referenceData) {
      for (rel of ifcFile.byType(referenceData.rel_class)) {
        if ((rel[referenceData.relating_element_attribute] === reference)) {
          rel.RelatedObjects.forEach((v: any) => relatedObjects.add(v));
        }
      }
    }
  } else {
    if (reference.isA("IfcExternalReference")) {
      for (const externalRel of reference.ExternalReferenceForResources) {
        externalRel.RelatedResourceObjects.forEach((v: any) => relatedObjects.add(v));
      }
    }
    referenceData = (REFERENCE_TYPES[ifcClass] ?? null);
    if (referenceData) {
      for (rel of reference[referenceData.inverse_attribute]) {
        rel.RelatedObjects.forEach((v: any) => relatedObjects.add(v));
      }
    }
  }
  return relatedObjects;
}

export function replaceElement(element: ifcopenshell.EntityInstance, replacement: ifcopenshell.EntityInstance): void {
  for (const inverse of element.file().getInverse(element)) {
    replaceAttribute(inverse, element, replacement);
  }
}

export function _isSetAttributeUncached(schemaIdentifier: string, ifcClass: string, index: number): boolean {
  const declaration: any = ifcopenshell.schemaByName(schemaIdentifier).declarationByName(ifcClass);
  const attribute = declaration.asEntity().attributeByIndex(index);
  const aggregation: any = attribute.typeOfAttribute().asAggregationType();
  return ((aggregation != null) && (aggregation.asAggregationType().typeOfAggregationString() === "set"));
}

const _isSetAttributeResults = new Map<string, any>();
export function _isSetAttribute(...args: Parameters<typeof _isSetAttributeUncached>): ReturnType<typeof _isSetAttributeUncached> {
  const key = JSON.stringify(args);
  if (!_isSetAttributeResults.has(key)) _isSetAttributeResults.set(key, _isSetAttributeUncached(...args));
  return _isSetAttributeResults.get(key);
}

export function replaceAttribute(element: ifcopenshell.EntityInstance, old: ifcopenshell.EntityInstance, new_: any): void {
  let seen: any, v: any;
  for (const [i, attributeValue] of Array.from<any>(element.entries().map(([, v]) => v)).entries()) {
    if (hasElementReference(attributeValue, old)) {
      let newValue: any = ifcopenshell.EntityInstance.walk(((v: any) => (v === old)), ((v: any) => new_), attributeValue);
      if (((Array.isArray(attributeValue)) && hasElementReference(attributeValue, new_) && _isSetAttribute(element.file().schemaIdentifier(), element.isA(), i))) {
        seen = new Set<any>();
        const deduplicated = [];
        for (v of newValue) {
          if (!seen.has(v)) {
            seen.add(v);
            deduplicated.push(v);
          }
        }
        newValue = (Array.from<any>(deduplicated) as any);
      }
      element.set(i, newValue);
    }
  }
}

export function hasElementReference(value: any, element: ifcopenshell.EntityInstance): boolean {
  if ((Array.isArray(value) || Array.isArray(value))) {
    for (const v of value) {
      if (hasElementReference(v, element)) {
        return true;
      }
    }
    return false;
  }
  return (value === element);
}

export function removeDeep(ifcFile: ifcopenshell.File | null, element: ifcopenshell.EntityInstance): void {
  if (!(ifcFile)) {
    ifcFile = element.file();
  }
  ifcFile.batch();
  const subgraph = Array.from<any>(ifcFile.traverseBreadthFirst(element, -1));
  const subgraphSet = new Set<any>(subgraph);
  for (const ref of ((items: any, step: number): any => { const list = Array.from<any>(items); const ordered = step > 0 ? list : list.reverse(); const kept = ordered.filter((_: any, i: number) => i % Math.abs(step) === 0); return typeof items === "string" ? kept.join("") : kept; })(subgraph, (-1))) {
    if ((ref.id() && (((other: Set<any>) => new Set<any>([...new Set<any>(ifcFile.getInverse(ref))].filter((v: any) => !other.has(v))))(new Set<any>(subgraphSet)).size === 0))) {
      ifcFile.remove(ref);
    }
  }
  ifcFile.unbatch();
}

export function batchRemoveDeep2(ifcFile: ifcopenshell.File): void {
  ifcFile.toDelete = new Set<any>();
}

export function unbatchRemoveDeep2(ifcFile: ifcopenshell.File): ifcopenshell.File {
  let result: any;
  if (!((ifcFile.toDelete != null))) throw new Error("AssertionError: ifc_file.to_delete is not None");
  const ifcString = ifcFile.toString();
  const lines = ifcString.split("\n")[Symbol.iterator]();
  const idsToDelete = [...Array.from<any>(ifcFile.toDelete).map((e: any) => (e.id()))].sort((a: any, b: any) => (a) - (b))[Symbol.iterator]();
  let idToDelete = ((r: IteratorResult<any>) => (r.done ? null : r.value))(idsToDelete.next());
  result = [];
  for (const line of lines) {
    if ((idToDelete == null)) {
      result.push(line);
      continue;
    }
    if (line.startsWith(`#${idToDelete}=`)) {
      idToDelete = ((r: IteratorResult<any>) => (r.done ? null : r.value))(idsToDelete.next());
    } else {
      result.push(line);
    }
  }
  ifcFile.toDelete = null;
  return ifcopenshell.File.fromString(result.join("\n"));
}

export function removeDeep2(ifcFile: ifcopenshell.File | null, element: ifcopenshell.EntityInstance, options: { alsoConsider?: Array<ifcopenshell.EntityInstance>; doNotDelete?: Iterable<ifcopenshell.EntityInstance>; } = {}): void {
  let { alsoConsider = [], doNotDelete = new Set<any>(), } = options;
  let e: any, processedIds: any, subelement: any, subelementId: any, toDelete: any;
  if (!(ifcFile)) {
    ifcFile = element.file();
  }
  const alsoConsiderIds = new Set<any>(Array.from<any>(alsoConsider).filter((e: any) => e.id()).map((e: any) => (e.id())));
  const doNotDeleteIds = new Set<any>(Array.from<any>(doNotDelete).filter((e: any) => e.id()).map((e: any) => (e.id())));
  if (!(ifcFile.isReferencedOnlyIn(element, Array.from<any>(alsoConsiderIds)))) {
    return null;
  }
  toDelete = new Set<any>();
  const subgraph = Array.from<any>(ifcFile.traverseBreadthFirst(element, -1));
  subgraph.push(...(alsoConsider as any));
  const subgraphIds = new Set<any>(subgraph.filter((e: any) => e.id()).map((e: any) => (e.id())));
  const fullyContainedSubgraphIds = new Set<any>(ifcFile.idsReferencedOnlyWithin(Array.from<any>(subgraphIds)));
  const subelementQueue = [element];
  processedIds = new Set<any>();
  while (subelementQueue.length > 0) {
    subelement = subelementQueue.shift();
    if (((subelementId = subelement.id()) && !processedIds.has(subelementId) && !doNotDeleteIds.has(subelementId) && fullyContainedSubgraphIds.has(subelementId))) {
      toDelete.add(subelement);
      subelementQueue.push(...(ifcFile.traverse(subelement, 1).slice(1) as any));
    }
    processedIds.add(subelementId);
  }
  const allowedReferrerIds = new Set<any>(Array.from<any>(toDelete).map((e: any) => (e.id())));
  Array.from<any>(alsoConsider).filter((e: any) => e.id()).map((e: any) => (e.id())).forEach((v: any) => allowedReferrerIds.add(v));
  while ((toDelete?.size ?? 0) > 0) {
    const stillFullyContainedIds = new Set<any>(ifcFile.idsReferencedOnlyWithin(Array.from<any>(allowedReferrerIds)));
    const newlyKept = Array.from<any>(toDelete).filter((e: any) => !stillFullyContainedIds.has(e.id()));
    if (!(newlyKept.length > 0)) {
      break;
    }
    for (e of newlyKept) {
      toDelete.delete(e);
      allowedReferrerIds.delete(e.id());
    }
  }
  if ((ifcFile.toDelete != null)) {
    toDelete.forEach((v: any) => ifcFile.toDelete.add(v));
    return null;
  }
  ifcFile.batch();
  try {
    for (subelement of toDelete) {
      ifcFile.remove(subelement);
    }
  } finally {
    ifcFile.unbatch();
  }
}

export function copy(ifcFile: ifcopenshell.File | null, element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (!(ifcFile)) {
    ifcFile = element.file();
  }
  const new_ = ifcFile.create(element.isA());
  for (const [i, attribute] of Array.from<any>(element.entries().map(([, v]) => v)).entries()) {
    if ((attribute == null)) {
      continue;
    }
    if ((new_.attributeName(i) === "GlobalId")) {
      new_.set(i, ifcopenshell.guid.new());
    } else {
      new_.set(i, attribute);
    }
  }
  return new_;
}

export function copyDeep(ifcFile: ifcopenshell.File | null, element: ifcopenshell.EntityInstance, options: { exclude?: Array<string> | null; excludeCallback?: any | null; copiedEntities?: Map<number, ifcopenshell.EntityInstance> | null; } = {}): ifcopenshell.EntityInstance {
  let { exclude = null, excludeCallback = null, copiedEntities = null, } = options;
  if (!(ifcFile)) {
    ifcFile = element.file();
  }
  if ((copiedEntities == null)) {
    copiedEntities = new Map<any, any>();
  } else {
    const copiedEntity = (copiedEntities.has(element.id()) ? copiedEntities.get(element.id()) : null);
    if (copiedEntity) {
      return copiedEntity;
    }
  }
  const new_ = ifcFile.create(element.isA());
  if (element.id()) {
    copiedEntities.set(element.id(), new_);
  }
  for (let [i, attribute] of Array.from<any>(element.entries().map(([, v]) => v)).entries()) {
    if ((attribute == null)) {
      continue;
    }
    if ((attribute instanceof ifcopenshell.EntityInstance)) {
      if ((exclude?.length > 0 && exclude.map((e: any) => (attribute.isA(e))).some(Boolean))) {
        
      } else if ((excludeCallback && excludeCallback(attribute))) {
        
      } else {
        attribute = copyDeep(ifcFile, attribute, { exclude, excludeCallback, copiedEntities });
      }
    } else if (((Array.isArray(attribute)) && attribute.length > 0 && (attribute[0] instanceof ifcopenshell.EntityInstance))) {
      if ((exclude?.length > 0 && exclude.map((e: any) => (attribute[0].isA(e))).some(Boolean))) {
        
      } else if ((excludeCallback && excludeCallback(attribute[0]))) {
        
      } else {
        attribute = Array.from<any>(attribute);
        for (const [j, item] of Array.from<any>(attribute).entries()) {
          attribute[j] = copyDeep(ifcFile, item, { exclude, excludeCallback, copiedEntities });
        }
      }
    }
    if ((new_.attributeName(i) === "GlobalId")) {
      new_.set(i, ifcopenshell.guid.new());
    } else {
      new_.set(i, attribute);
    }
  }
  return new_;
}

export function hasProperty(product: ifcopenshell.EntityInstance, propertyName: string): boolean {
  if (!(propertyName)) {
    return true;
  }
  const qtos = getPsets(product, { qtosOnly: true });
  return Array.from<any>(Object.values<any>(qtos)).map((quantities: any) => (Object.keys(quantities).includes(propertyName))).some(Boolean);
}

export function getOpenings(element: ifcopenshell.EntityInstance): any[] {
  let aggregate: any;
  const yielded: any[] = [];
  for (const elementRel of ("HasOpenings" in Object(element) ? element["HasOpenings"] : [])) {
    yielded.push(elementRel);
  }
  if ((aggregate = getAggregate(element))) {
    yielded.push(...getOpenings(aggregate));
  }
  return yielded;
}

export function hasOpenings(element: ifcopenshell.EntityInstance): boolean {
  return Boolean((getOpenings(element)[0] ?? false));
}

export function getMaterialLayers(element: ifcopenshell.EntityInstance): Array<PrioritisedLayer> {
  const material = getMaterial(element, { shouldSkipUsage: true });
  if ((!(material) || !(material.isA("IfcMaterialLayerSet")))) {
    return [];
  }
  return material.MaterialLayers.map((layer: any) => (PrioritisedLayer((("Priority" in Object(layer) ? layer["Priority"] : 0) || 0), layer.Material, layer.LayerThickness)));
}

export function getMaterialProfiles(element: ifcopenshell.EntityInstance): Array<PrioritisedProfile> {
  const material = getMaterial(element, { shouldSkipUsage: true });
  if ((!(material) || !(material.isA("IfcMaterialProfileSet")))) {
    return [];
  }
  return material.MaterialProfiles.map((materialProfile: any) => (PrioritisedProfile((("Priority" in Object(materialProfile) ? materialProfile["Priority"] : 0) || 0), materialProfile.Material, materialProfile.Profile)));
}

export function iterTopConnections(element: ifcopenshell.EntityInstance): any[] {
  const yielded: any[] = [];
  for (const rel of (("ConnectedFrom" in Object(element) ? element["ConnectedFrom"] : []) ?? [])) {
    if ((!(rel.isA("IfcRelConnectsElements")) || (rel.Description !== "TOP"))) {
      continue;
    }
    const connected = rel.RelatingElement;
    if ((connected != null)) {
      yielded.push([connected, rel]);
    }
  }
  return yielded;
}
