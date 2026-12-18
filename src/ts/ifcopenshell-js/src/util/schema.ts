// Transpiled from src/ifcopenshell-python/ifcopenshell/util/schema.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as tupleKeys from "../helpers/collections.js";
import * as util_attribute from "../util/attribute.js";

export const cwd: string = new URL(".", import.meta.url).href;

export type IFC_SCHEMA = "IFC2X3" | "IFC4" | "IFC4X3";

export function getFallbackSchema(version: string): IFC_SCHEMA {
  if (version.startsWith("IFC4X3")) {
    version = "IFC4X3";
  } else if (version.startsWith("IFC4")) {
    version = "IFC4";
  } else if (version.startsWith("IFC2X3")) {
    version = "IFC2X3";
  } else {
    if (!(false)) throw new Error(`Unexpected schema version: ${version}.`);
  }
  return version as IFC_SCHEMA;
}

export function getDeclaration(element: ifcopenshell.EntityInstance): any {
  return element.declaration();
}

export function isA(declaration: any, ifcClass: string): boolean {
  return declaration.isA(ifcClass);
}

export function getSupertypes(declaration: any): Array<any> {
  const results = [];
  while (true) {
    if (!((declaration = declaration.asEntity().supertype()))) {
      break;
    }
    results.push(declaration);
  }
  return results;
}

export function getSubtypes(declaration: any): Array<any> {
  let results: any, subtype: any;
  function getClasses(decl: any): Array<any> {
    let results: any;
    results = [];
    if (!(decl.asEntity().isAbstract())) {
      results.push(decl);
    }
    for (const subtype of decl.asEntity().subtypes()) {
      results.push(...(getClasses(subtype) as any));
    }
    return results;
  }

  return getClasses(declaration);
}

export function _enumValueOutsideTarget(attribute: any, value: any): boolean {
  let enumItems: any;
  if (!((typeof value === "string"))) {
    return false;
  }
  try {
    enumItems = util_attribute.getEnumItems(attribute);
  } catch (error) {
    return false;
  }
  return !enumItems.includes(value);
}

export function geometryClassesIntroducedAfterUncached(targetSchema: string, options: { sourceSchema?: string; } = {}): ReadonlySet<string> {
  let { sourceSchema = "IFC4", } = options;
  let cursor: any, decl: any, result: any;
  const source: any = ifcopenshell.schemaByName(sourceSchema);
  const target: any = ifcopenshell.schemaByName(targetSchema);
  const targetNames = new Set<any>(Array.from<any>(target.entities()).map((decl: any) => (decl.name())));
  result = new Set<any>();
  for (decl of source.entities()) {
    if (targetNames.has(decl.name())) {
      continue;
    }
    cursor = decl;
    while ((cursor != null)) {
      if ((cursor.name() === "IfcRepresentationItem")) {
        result.add(decl.name());
        break;
      }
      cursor = cursor.asEntity().supertype();
    }
  }
  return tupleKeys.frozenset(result);
}

const geometryClassesIntroducedAfterResults = new Map<string, any>();
export function geometryClassesIntroducedAfter(...args: Parameters<typeof geometryClassesIntroducedAfterUncached>): ReturnType<typeof geometryClassesIntroducedAfterUncached> {
  const key = JSON.stringify(args);
  if (!geometryClassesIntroducedAfterResults.has(key)) geometryClassesIntroducedAfterResults.set(key, geometryClassesIntroducedAfterUncached(...args));
  return geometryClassesIntroducedAfterResults.get(key);
}

export function ifc4OnlyGeometryClasses(): ReadonlySet<string> {
  return geometryClassesIntroducedAfter("IFC2X3", { sourceSchema: "IFC4" });
}

export function reassignClass(ifcFile: ifcopenshell.File | null, element: ifcopenshell.EntityInstance, newClass: string): ifcopenshell.EntityInstance {
  let declaration: any, index: any, inverse: any, newElement: any;
  if ((element.isA() === newClass)) {
    return element;
  }
  if (!(ifcFile)) {
    ifcFile = element.file();
  }
  const schema: any = ifcopenshell.schemaByName(ifcFile.schemaIdentifier());
  try {
    declaration = schema.declarationByName(newClass);
  } catch (error) {
    throw new Error(`Class of ${element} could not be changed to ${newClass} as the class does not exist in schema ${ifcFile.schemaIdentifier()}.`);
  }
  const info = element.getInfo();
  const newAttributes: any = ({  });
  for (const attribute of declaration.asEntity().allAttributes()) {
    const name = attribute.name();
    const oldAttribute = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(info, name);
    if ((oldAttribute != null)) {
      if ((util_attribute.getPrimitiveType(attribute) === "enum")) {
        if (util_attribute.getEnumItems(attribute).includes((oldAttribute as string))) {
          newAttributes[name] = oldAttribute;
        }
      } else {
        newAttributes[name] = oldAttribute;
      }
    }
  }
  const inversePairs = ifcFile.getInverse(element, { allowDuplicate: true, withAttributeIndices: true });
  ifcFile.remove(element);
  try {
    newElement = ifcFile.create(newClass, { ...newAttributes }, info["id"]);
  } catch (error) {
    console.log(`Class of ${element} could not be changed to ${newClass}`);
    const oldClass = ((v: any) => (delete info["type"], v))(info["type"]);
    return ifcFile.create(oldClass, { ...info });
  }
  for (const inversePair of inversePairs) {
    [inverse, index] = inversePair;
    if ((inverse[index] == null)) {
      inverse.set(index, newElement);
    } else if ((Array.isArray(inverse[index]))) {
      const item = Array.from<any>(inverse[index]);
      item.push(newElement);
      inverse.set(index, item);
    }
  }
  return newElement;
}

export class BatchReassignClass {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  constructor(file: ifcopenshell.File) {
    this.file = file;
    this.purge();
  }

  reassign(element: ifcopenshell.EntityInstance, newClass: string): ifcopenshell.EntityInstance {
    let attribute: any, i: any, index: any, inverse: any, newElement: any;
    try {
      newElement = this.file.create(newClass);
    } catch (error) {
      console.log(`Class of ${element} could not be changed to ${newClass}`);
      return element;
    }
    const newAttributes = Array.from<any>(Array.from<any>(newElement.entries().map(([, v]) => v)).entries()).map(([i, attribute]: any) => (newElement.attributeName(i)));
    for ([i, attribute] of Array.from<any>(element.entries().map(([, v]) => v)).entries()) {
      try {
        newElement.set(newAttributes.indexOf(element.attributeName(i)), attribute);
      } catch (error) {
        continue;
      }
    }
    for (const inversePair of this.file.getInverse(element, { allowDuplicate: true, withAttributeIndices: true })) {
      [inverse, index] = inversePair;
      ((this.replacements.has(inverse) ? this.replacements : this.replacements.set(inverse, new Map<any, any>())).get(inverse).has(index) ? (this.replacements.has(inverse) ? this.replacements : this.replacements.set(inverse, new Map<any, any>())).get(inverse) : (this.replacements.has(inverse) ? this.replacements : this.replacements.set(inverse, new Map<any, any>())).get(inverse).set(index, new Map<any, any>())).get(index).set(element, newElement);
    }
    this.toDelete.add(element);
    return newElement;
  }

  unbatch(): any {
    for (const [inverse, replacements] of [...this.replacements.entries()]) {
      for (const [index, elementMap] of [...replacements.entries()]) {
        const value = inverse[index];
        const new_: any = ifcopenshell.EntityInstance.walk(((x: any) => true), ((v: any) => (elementMap.has(v) ? elementMap.get(v) : v)), value);
        if ((value !== new_)) {
          inverse.set(index, new_);
        }
      }
    }
    for (const element of this.toDelete) {
      this.file.remove(element);
    }
    this.purge();
    return null;
  }

  purge(): void {
    this.replacements = new Map<any, any>();
    this.toDelete = new Set<any>();
  }

}

export class Migrator {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  migrated_ids!: Map<number, number>;
  attribute_overrides!: Map<number, Map<number, string>>;
  constructor(options: { fallbackElementToProxy?: boolean; } = {}) {
    let { fallbackElementToProxy = false, } = options;
    this.fallback_element_to_proxy = fallbackElementToProxy;
    this.migrated_ids = new Map<any, any>();
    this.attribute_overrides = new Map<any, any>();
    this.class_4_to_2x3 = JSON.parse(new TextDecoder().decode(ifcopenshell.readResource(String([cwd, "class_4_to_2x3.json"].join("/")))));
    this.class_2x3_to_4 = JSON.parse(new TextDecoder().decode(ifcopenshell.readResource(String([cwd, "class_2x3_to_4.json"].join("/")))));
    this.attributes_mapping = new Map<any, any>([[tupleKeys.key(["IFC4", "IFC2X3"]), JSON.parse(new TextDecoder().decode(ifcopenshell.readResource(String([cwd, "attribute_4_to_2x3.json"].join("/")))))], [tupleKeys.key(["IFC4X3", "IFC4"]), JSON.parse(new TextDecoder().decode(ifcopenshell.readResource(String([cwd, "attribute_4x3_to_4.json"].join("/")))))]]);
    this.default_values = ({ "ChangeAction": "NOCHANGE", "CompositionType": "ELEMENT", "CrossSectionArea": 1, "DataValue": 0, "DefinedValues": [0], "DefiningValues": [0], "DestabilizingLoad": false, "Edition": "", "EndParam": 1.0, "EnumerationValues": [0], "GeodeticDatum": "", "Intent": "", "IsHeading": false, "ListValues": [0], "LongitudinalBarCrossSectionArea": 1, "LongitudinalBarNominalDiameter": 1, "LongitudinalBarSpacing": 1, "Name": "", "NominalDiameter": 1, "PredefinedType": "NOTDEFINED", "RowCells": [0], "SequenceType": "NOTDEFINED", "Source": "", "StartParam": 0.0, "TransverseBarCrossSectionArea": 1, "TransverseBarNominalDiameter": 1, "TransverseBarSpacing": 1, "InteriorOrExteriorSpace": "NOTDEFINED", "AssemblyPlace": "NOTDEFINED" });
    this.default_entities = ({ "CurrentValue": null, "DepreciatedValue": null, "Jurisdiction": null, "OriginalValue": null, "Owner": null, "OwnerHistory": null, "Position": null, "PropertyReference": null, "RepresentationContexts": null, "ResponsiblePerson": null, "ResponsiblePersons": null, "Rows": null, "TotalReplacementCost": null, "UnitsInContext": null, "User": null });
  }

  preprocess(..._args: any[]): any {
    throw new Error("Unsupported Python in Migrator.preprocess: ifcopenshell.file.assign_header_from is not exposed");
  }
  migrate(element: ifcopenshell.EntityInstance, newFile: ifcopenshell.File): ifcopenshell.EntityInstance {
    if ((element.id() === 0)) {
      let ifcClass = element.isA();
      if (((ifcClass === "IfcCountMeasure") && (newFile.schema() === "IFC4X3"))) {
        const value = element.wrappedValue;
        if (((typeof value === "number" && !Number.isInteger(value)))) {
          ifcClass = "IfcNumericMeasure";
        }
      }
      return newFile.create(ifcClass, [element.wrappedValue]);
    }
    try {
      return newFile.byId(this.migrated_ids.get(element.id()));
    } catch (error) {
      
    }
    const schema: any = ifcopenshell.schemaByName(newFile.schemaIdentifier());
    let newElement = this.migrateClass(element, newFile);
    const newElementSchema: any = schema.declarationByName(newElement.isA()).asEntity();
    if ((newElementSchema == null)) {
      return element;
    }
    newElement = this.migrateAttributes(element, newFile, newElement, newElementSchema);
    this.migrated_ids.set(element.id(), newElement.id());
    return newElement;
  }

  static _isSubclassOf(ifcClass: string, ancestor: string, sourceFile: ifcopenshell.File): boolean {
    const schema: any = ifcopenshell.schemaByName(sourceFile.schemaIdentifier());
    try {
      return isA(schema.declarationByName(ifcClass), ancestor);
    } catch (error) {
      return false;
    }
    return null;
  }

  migrateClass(element: ifcopenshell.EntityInstance, newFile: ifcopenshell.File): ifcopenshell.EntityInstance {
    let equivalent: any;
    let ifcClass = element.isA();
    if (((ifcClass === "IfcQuantityCount") && (newFile.schema() === "IFC4X3"))) {
      const value = (element.get(3) as any);
      if (((typeof value === "number" && !Number.isInteger(value)))) {
        ifcClass = "IfcQuantityNumber";
      }
    }
    try {
      return newFile.create(ifcClass);
    } catch (error) {
      
    }
    if ((newFile.schema() === "IFC2X3")) {
      equivalent = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(this.class_4_to_2x3, ifcClass);
    } else if ((newFile.schema() === "IFC4")) {
      equivalent = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(this.class_2x3_to_4, ifcClass);
    } else {
      equivalent = null;
    }
    if ((!(equivalent) && (newFile.schema() === "IFC2X3") && this.fallback_element_to_proxy)) {
      if (Migrator._isSubclassOf(ifcClass, "IfcElement", element.file())) {
        equivalent = "IfcBuildingElementProxy";
      } else if (Migrator._isSubclassOf(ifcClass, "IfcElementType", element.file())) {
        equivalent = "IfcBuildingElementProxyType";
      }
    }
    if (!(equivalent)) {
      const inverses = element.file().getInverse(element);
      let inverseHint = Array.from<any>(Array.from<any>(inverses).slice(0, 3)).map((i: any) => (`#${i.id()}=${i.isA()}`)).join(", ");
      if ((inverses.size > 3)) {
        inverseHint += `, … (+${(inverses.size - 3)} more)`;
      }
      throw new Error(`Cannot migrate #${element.id()}=${ifcClass} to schema ${newFile.schema()}: no direct equivalent exists. Referenced by: ${(inverseHint || "(no inverses)")}.`);
    }
    return newFile.create(equivalent);
  }

  migrateAttributes(element: ifcopenshell.EntityInstance, newFile: ifcopenshell.File, newElement: ifcopenshell.EntityInstance, newElementSchema: any): ifcopenshell.EntityInstance {
    for (const [attributeIndex, value] of [...(this.attribute_overrides.has(element.id()) ? this.attribute_overrides.get(element.id()) : new Map<any, any>()).entries()]) {
      newElement.set(attributeIndex, value);
    }
    for (const [i, attribute] of Array.from<any>(newElementSchema.asEntity().allAttributes()).entries()) {
      if (newElementSchema.asEntity().derived()[i]) {
        continue;
      }
      this.migrateAttribute(attribute, element, newFile, newElement, newElementSchema);
    }
    return newElement;
  }

  findEquivalentAttribute(newElement: ifcopenshell.EntityInstance, attribute: any, element: ifcopenshell.EntityInstance, attributesMapping: { [key: string]: { [key: string]: string } }, options: { reverseMapping?: boolean; } = {}): any | null {
    let { reverseMapping = false, } = options;
    let equivalent: any;
    const ifcClass = newElement.isA();
    const attrName = attribute.name();
    try {
      if (reverseMapping) {
        const equivalentMap = attributesMapping[ifcClass];
        equivalent = Array.from<any>(Object.keys(equivalentMap))[Array.from<any>(Object.values<any>(equivalentMap)).indexOf(attrName)];
      } else {
        equivalent = attributesMapping[ifcClass][attrName];
      }
      if ((equivalent in Object(element))) {
        return element[equivalent];
      } else {
        return null;
      }
    } catch (e) {
      if (((ifcClass === "IfcQuantityNumber") && (attrName === "NumberValue") && (newElement.file().schema() === "IFC4X3") && element.isA("IfcQuantityCount"))) {
        return (element.get(3) as any);
      }
      console.log(`Unable to find equivalent attribute of ${attrName} to migrate from ${element} to ${newElement}`);
      throw e;
    }
    return null;
  }

  migrateAttribute(attribute: any, element: ifcopenshell.EntityInstance, newFile: ifcopenshell.File, newElement: ifcopenshell.EntityInstance, newElementSchema: any): void {
    let isOptional: any;
    const oldFile = element.file();
    let value = undefined;
    if ((attribute.name() in Object(element))) {
      value = element[attribute.name()];
    } else if (((newFile.schema() === "IFC2X3") && (oldFile.schema() === "IFC4"))) {
      try {
        value = this.findEquivalentAttribute(newElement, attribute, element, this.attributes_mapping.get(tupleKeys.key(["IFC4", "IFC2X3"])), { reverseMapping: true });
      } catch (error) {
        return null;
      }
    } else if (((newFile.schema() === "IFC4") && (oldFile.schema() === "IFC2X3"))) {
      try {
        value = this.findEquivalentAttribute(newElement, attribute, element, this.attributes_mapping.get(tupleKeys.key(["IFC4", "IFC2X3"])));
      } catch (error) {
        return null;
      }
    } else if (((newFile.schema() === "IFC4X3") && (oldFile.schema() === "IFC4"))) {
      try {
        value = this.findEquivalentAttribute(newElement, attribute, element, this.attributes_mapping.get(tupleKeys.key(["IFC4X3", "IFC4"])));
      } catch (error) {
        return null;
      }
    } else if (((newFile.schema() === "IFC4") && (oldFile.schema() === "IFC4X3"))) {
      try {
        value = this.findEquivalentAttribute(newElement, attribute, element, this.attributes_mapping.get(tupleKeys.key(["IFC4X3", "IFC4"])), { reverseMapping: true });
      } catch (error) {
        return null;
      }
    }
    if ((value === undefined)) {
      console.log(`Couldn't match attribute ${attribute.name()} by name to migrate from ${element} to ${newElement} and there is no special mapping to handle migration from ${oldFile.schema()} -> ${newFile.schema()}`);
      return null;
    }
    isOptional = attribute.optional();
    if (((value == null) && !(isOptional))) {
      value = this.generateDefaultValue(attribute, newFile);
      if ((value == null)) {
        console.log(`Failed to generate default value for ${attribute.name()} on ${element}`);
      }
    } else if ((value instanceof ifcopenshell.EntityInstance)) {
      value = this.migrate(value, newFile);
    } else if ((Array.isArray(value) || Array.isArray(value))) {
      if ((value && (value[0] instanceof ifcopenshell.EntityInstance))) {
        const newValue = [];
        for (const item of value) {
          newValue.push(this.migrate(item, newFile));
        }
        value = newValue;
      }
    }
    if ((value != null)) {
      if (_enumValueOutsideTarget(attribute, value)) {
        return null;
      }
      (newElement[attribute.name()] = value);
    }
  }

  generateDefaultValue(attribute: any, newFile: ifcopenshell.File): any {
    let typeName: any;
    if (Object.hasOwn(this.default_values as object, attribute.name())) {
      return this.default_values[attribute.name()];
    } else if ((attribute.name() === "Position")) {
      try {
        typeName = attribute.typeOfAttribute().asNamedType().declaredType().name();
      } catch (error) {
        typeName = null;
      }
      if ((typeName === "IfcAxis2Placement2D")) {
        return newFile.create("IfcAxis2Placement2D", { Location: newFile.create("IfcCartesianPoint", [[0.0, 0.0]]) });
      }
      if ((typeName === "IfcAxis2Placement3D")) {
        return newFile.create("IfcAxis2Placement3D", { Location: newFile.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]) });
      }
    } else if ((attribute.name() === "OwnerHistory")) {
      this.default_entities[attribute.name()] = newFile.create("IfcOwnerHistory", { ...({ "OwningUser": newFile.create("IfcPersonAndOrganization", { ...({ "ThePerson": newFile.create("IfcPerson"), "TheOrganization": newFile.create("IfcOrganization", { ...({ "Name": "IfcOpenShell Migrator" }) }) }) }), "OwningApplication": newFile.create("IfcApplication", { ...({ "ApplicationDeveloper": newFile.create("IfcOrganization", { ...({ "Name": "IfcOpenShell Migrator" }) }), "Version": "Works for me", "ApplicationFullName": "IfcOpenShell Migrator", "ApplicationIdentifier": "IfcOpenShell Migrator" }) }), "ChangeAction": "NOCHANGE", "CreationDate": Math.trunc(Number((Date.now() / 1000))) }) });
    }
    return ((d: any, k: any) => (k in Object(d) ? d[k] : null))(this.default_entities, attribute.name());
  }

}
