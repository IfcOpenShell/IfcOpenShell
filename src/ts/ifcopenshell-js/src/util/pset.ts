// Transpiled from src/ifcopenshell-python/ifcopenshell/util/pset.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as util_schema from "../util/schema.js";
import * as util_type from "../util/type.js";

export let templates: Partial<Record<"IFC2X3" | "IFC4" | "IFC4X3", PsetQto>> = ({  });

export function getTemplate(schemaIdentiier: string): PsetQto {
  const schema = util_schema.getFallbackSchema(schemaIdentiier);
  if (!Object.hasOwn(templates as object, schema)) {
    templates[schema] = new PsetQto(schema);
  }
  return templates[schema];
}

export class PsetQto {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  templates_path: Partial<Record<"IFC2X3" | "IFC4" | "IFC4X3", string>> = ({ "IFC2X3": "Pset_IFC2X3.ifc", "IFC4": "Pset_IFC4_ADD2.ifc", "IFC4X3": "Pset_IFC4X3.ifc" });
  templates!: Array<ifcopenshell.File>;
  constructor(schema: string, options: { templates?: Array<ifcopenshell.File> | null; } = {}) {
    let { templates = null, } = options;
    let ifcFile: any;
    this.schema = ifcopenshell.schemaByName(schema);
    if (!(templates?.length > 0)) {
      const folderPath = String(import.meta.url).replace(/[\\/][^\\/]*[\\/]?$/, "");
      const path = String([folderPath, "schema", this.templates_path[schema]].join("/"));
      ifcFile = ifcopenshell.openPath(String(path));
      templates = [ifcFile];
      if ((schema === "IFC4")) {
        for (const element of templates[0].byType("IfcPropertySetTemplate")) {
          if ((element.TemplateType === "QTO_OCCURRENCEDRIVEN")) {
            element.TemplateType = "QTO_TYPEDRIVENOVERRIDE";
          }
        }
      }
    }
    this.templates = templates;
  }

  getApplicable(options: { ifcClass?: any; predefinedType?: any; psetOnly?: any; qtoOnly?: any; schema?: string; } = {}): Array<ifcopenshell.EntityInstance> {
    let { ifcClass = "", predefinedType = "", psetOnly = false, qtoOnly = false, schema = "IFC4", } = options;
    const anyClass = !(ifcClass);
    let entity = null;
    if (!(anyClass)) {
      entity = this.schema.declarationByName(ifcClass).asEntity();
      if (!(entity)) throw new Error("AssertionError: entity");
    }
    const result = [];
    for (const template of this.templates) {
      for (const propSet of template.byType("IfcPropertySetTemplate")) {
        if (psetOnly) {
          if ((propSet.TemplateType && propSet.TemplateType.startsWith("QTO_"))) {
            continue;
          }
        }
        if (qtoOnly) {
          if ((propSet.TemplateType && propSet.TemplateType.startsWith("PSET_"))) {
            continue;
          }
        }
        if ((anyClass || (entity && this.isApplicable(entity, (propSet.ApplicableEntity || "IfcRoot"), { predefinedType, templateType: propSet.TemplateType, schema })))) {
          result.push(propSet);
        }
      }
    }
    return result;
  }

  getApplicableNames(ifcClass: string, options: { predefinedType?: string; psetOnly?: boolean; qtoOnly?: boolean; schema?: string; } = {}): Array<string> {
    let { predefinedType = "", psetOnly = false, qtoOnly = false, schema = "IFC4", } = options;
    return this.getApplicable({ ifcClass, predefinedType, psetOnly, qtoOnly, schema }).map((propSet: any) => (propSet.Name));
  }

  isApplicable(entity: any, applicables: string, options: { predefinedType?: string; templateType?: string; schema?: string; } = {}): boolean {
    let { predefinedType = "", templateType = "NOTDEFINED", schema = "IFC4", } = options;
    let matchedType: any;
    for (const applicable of applicables.split(",")) {
      const match = /^(?:(\w+)(\[\w+\])*\/*(\w+)*(\[\w+\])*)/.exec(applicable);
      if (!(match)) {
        continue;
      }
      matchedType = (match[3] ?? null);
      if ((matchedType && !(predefinedType))) {
        continue;
      } else if ((matchedType && (predefinedType.toLowerCase() !== (match[3] ?? null).toLowerCase()))) {
        continue;
      }
      const applicableClass = (match[1] ?? null);
      if (util_schema.isA(entity, applicableClass)) {
        return true;
      }
      templateType = (templateType || "");
      if ((templateType.includes("TYPE") && util_schema.isA(entity, "IfcTypeObject"))) {
        let types = util_type.getApplicableTypes(applicableClass, { schema });
        if (!(types.length > 0)) {
          let occurrenceClass = null;
          try {
            occurrenceClass = this.schema.declarationByName((applicableClass + "Type"));
          } catch (error) {
            try {
              occurrenceClass = this.schema.declarationByName(("IfcType" + applicableClass.slice(3)));
            } catch (error) {
              
            }
          }
          if (occurrenceClass) {
            types = [occurrenceClass.name()];
          }
        }
        for (const ifcType of types) {
          if (["IfcTypeProduct", "IfcTypeObject"].includes(ifcType as any)) {
            continue;
          }
          if (util_schema.isA(entity, ifcType)) {
            return true;
          }
        }
      }
    }
    return false;
  }

  getByName(name: string): ifcopenshell.EntityInstance | null {
    for (const template of this.templates) {
      for (const propSet of template.byType("IfcPropertySetTemplate")) {
        if ((propSet.Name === name)) {
          return propSet;
        }
      }
    }
    return null;
  }

  isTemplated(name: string): boolean {
    return Boolean(this.getByName(name));
  }

}

export function getPsetTemplateType(psetTemplate: ifcopenshell.EntityInstance): "PSET" | "QTO" | null {
  const templateType = psetTemplate.TemplateType;
  if (templateType) {
    if (templateType.startsWith("PSET_")) {
      return "PSET";
    } else if (templateType.startsWith("QTO_")) {
      return "QTO";
    }
  }
  const psetTypes = new Set<any>();
  for (const prop of psetTemplate.HasPropertyTemplates) {
    const propTemplateType = prop.TemplateType;
    if (propTemplateType) {
      if (propTemplateType.startsWith("P_")) {
        psetTypes.add("PSET");
      } else {
        psetTypes.add("QTO");
      }
    }
  }
  const psetType = ((psetTypes.size === 1) ? ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(psetTypes[Symbol.iterator]().next()) : null);
  return psetType;
}

export type ApplicableEntity = { value: string; ifc_class: string; predefined_type: string | null; performance_history: boolean; }; export const ApplicableEntity = (value: string, ifcClass: string, predefinedType: string | null, performanceHistory: boolean): ApplicableEntity => ({ value, ifc_class: ifcClass, predefined_type: predefinedType, performance_history: performanceHistory });

export function parseApplicableEntity(applicableEntity: string): Array<ApplicableEntity> {
  let ifcClass: any, items: any, parts: any, performanceHistory: any, predefinedType: any;
  items = [];
  for (let item of applicableEntity.split(",")) {
    const value = item;
    [item, predefinedType] = (((parts = item.split("/")).length > 1) ? parts : [item, null]);
    [ifcClass, performanceHistory] = (((parts = item.split("[")).length > 1) ? [parts[0], true] : [item, false]);
    items.push(ApplicableEntity(value, ifcClass, predefinedType, performanceHistory));
  }
  return items;
}

export function convertApplicableEntitiesToQuery(applicableEntities: Array<ApplicableEntity>): string {
  let parts: any;
  parts = [];
  for (const entity of applicableEntities) {
    let part = entity.ifc_class;
    if (entity.predefined_type) {
      part += `, PredefinedType="${entity.predefined_type}"`;
    }
    parts.push(part);
  }
  return parts.join(" + ");
}
