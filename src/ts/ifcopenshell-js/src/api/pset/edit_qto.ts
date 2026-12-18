// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/edit_qto.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_pset from "../../util/pset.js";

export const FLOAT_TYPE_KEYWORDS: any = [["Area", ["area"]], ["Volume", ["volume"]], ["Weight", ["weight", "mass"]], ["Length", ["length", "width", "height", "depth", "distance"]], ["Time", ["time", "duration"]]];

export type PROP_VALUE_TYPE = ifcopenshell.EntityInstance | number | number | { [key: string]: PROP_VALUE_TYPE };

export function editQto(file: ifcopenshell.File, qto: ifcopenshell.EntityInstance, options: { name?: string; properties?: { [key: string]: PROP_VALUE_TYPE } | null; psetTemplate?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { name = null, properties = null, psetTemplate = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(qto, name, ((Object.keys(properties ?? {}).length > 0) ? properties : ({  })), psetTemplate); return; }
}

export const _NO_UNIT: any = ({});

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  static unpackUnitValue(valueCandidate: any): [any, any] {
    if ((((valueCandidate !== null && Object.getPrototypeOf(valueCandidate) === Object.prototype)) && Object.hasOwn(valueCandidate as object, "Unit"))) {
      return [valueCandidate["Unit"], valueCandidate["NominalValue"]];
    }
    return [_NO_UNIT, valueCandidate];
  }

  execute(qto: ifcopenshell.EntityInstance, name: string, properties: { [key: string]: PROP_VALUE_TYPE }, psetTemplate: ifcopenshell.EntityInstance | null): void {
    let qtoIdx = 5;
    if (qto.isA("IfcPhysicalComplexQuantity")) {
      qtoIdx = 2;
    }
    properties = ({ ...properties });
    this.updateQtoName(qto, name);
    const qtoTemplate = this.loadQtoTemplate(qto, psetTemplate);
    this.updateExistingProperties(qto, qtoIdx, properties);
    const newProperties = this.addNewProperties(properties, qtoTemplate);
    this.extendQtoWithNewProperties(qto, qtoIdx, newProperties);
  }

  updateQtoName(qto: ifcopenshell.EntityInstance, name: string): void {
    if (name) {
      qto.Name = name;
    }
  }

  loadQtoTemplate(qto: ifcopenshell.EntityInstance, psetTemplate: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance | null {
    if (psetTemplate) {
      return psetTemplate;
    }
    const psetqto = util_pset.getTemplate(this.file.schemaIdentifier());
    return psetqto.getByName(qto.Name);
  }

  updateExistingProperties(qto: ifcopenshell.EntityInstance, qtoIdx: number, properties: { [key: string]: PROP_VALUE_TYPE }): void {
    for (const prop of (qto[qtoIdx] ?? [])) {
      this.updateExistingProperty(prop, properties);
    }
  }

  updateExistingProperty(prop: ifcopenshell.EntityInstance, properties: { [key: string]: PROP_VALUE_TYPE }): void {
    let unit: any;
    if (!Object.hasOwn(properties as object, prop.Name)) {
      return null;
    }
    let value = properties[prop.Name];
    const name = prop.Name;
    if ((value == null)) {
      this.file.remove(prop);
    } else if ((prop.isA("IfcPhysicalComplexQuantity") && ((value !== null && Object.getPrototypeOf(value) === Object.prototype)) && !Object.hasOwn(value as object, "Unit"))) {
      prop.Discrimination = ((d: any, k: any) => (k in Object(d) ? d[k] : prop.Discrimination))(value, "Discrimination");
      editQto(this.file, prop, { properties: value["HasQuantities"] });
    } else if (prop.isA("IfcPhysicalSimpleQuantity")) {
      [unit, value] = Usecase.unpackUnitValue(value);
      value = ((value instanceof ifcopenshell.EntityInstance) ? value.wrappedValue : value);
      if (((this.file.schema() === "IFC4X3") && prop.isA("IfcQuantityCount"))) {
        prop.set(3, Math.trunc(Number(value)));
      } else {
        prop.set(3, Number(value));
      }
      if ((unit !== _NO_UNIT)) {
        prop.Unit = unit;
      }
    }
    delete properties[name];
  }

  addNewProperties(properties: { [key: string]: PROP_VALUE_TYPE }, qtoTemplate: ifcopenshell.EntityInstance | null): Array<ifcopenshell.EntityInstance> {
    let unit: any;
    const newProperties = [];
    for (let [name, value] of Object.entries<any>(properties)) {
      if ((value == null)) {
        continue;
      }
      if ((((value !== null && Object.getPrototypeOf(value) === Object.prototype)) && !Object.hasOwn(value as object, "Unit"))) {
        const complexQto = this.file.create("IfcPhysicalComplexQuantity", { Name: name, Discrimination: value["Discrimination"] });
        newProperties.push(complexQto);
        editQto(this.file, complexQto, { properties: value["HasQuantities"] });
      } else {
        [unit, value] = Usecase.unpackUnitValue(value);
        const propertyType = this.getCanonicalPropertyType(name, value, qtoTemplate);
        value = ((value instanceof ifcopenshell.EntityInstance) ? value.wrappedValue : value);
        const kwargs: any = ({ "Name": name, [`${propertyType}Value`]: value });
        if (((unit != null) && (unit !== _NO_UNIT))) {
          kwargs["Unit"] = unit;
        }
        newProperties.push(this.file.create(`IfcQuantity${propertyType}`, { ...kwargs }));
      }
    }
    return newProperties;
  }

  extendQtoWithNewProperties(qto: ifcopenshell.EntityInstance, qtoIdx: number, newProperties: any): void {
    const props = (qto[qtoIdx] ? Array.from<any>(qto[qtoIdx]) : []);
    props.push(...(newProperties as any));
    qto.set(qtoIdx, props);
  }

  getCanonicalPropertyType(name: string, value: any, qtoTemplate: ifcopenshell.EntityInstance | null): string {
    if ((value instanceof ifcopenshell.EntityInstance)) {
      let result = value.isA().replaceAll("Ifc", "").replaceAll("Measure", "");
      if ((result === "Numeric")) {
        result = "Number";
      } else if ((result === "Mass")) {
        result = "Weight";
      }
      return result;
    }
    if (qtoTemplate) {
      for (const propTemplate of qtoTemplate.HasPropertyTemplates) {
        if ((propTemplate.Name !== name)) {
          continue;
        }
        return ((s: string) => s.charAt(0).toUpperCase() + s.slice(1).toLowerCase())(propTemplate.TemplateType.slice(2).toLowerCase());
      }
    }
    return inferPropertyType(name, value);
  }

}

export function inferPropertyType(name: string, value: any): string {
  const nameLower = name.toLowerCase();
  if (((typeof value === "number" && !Number.isInteger(value)))) {
    for (const [category, keywords] of FLOAT_TYPE_KEYWORDS) {
      if (Array.from<any>(keywords).map((keyword: any) => (nameLower.includes(keyword))).some(Boolean)) {
        return category;
      }
    }
    return "Length";
  } else if (((typeof value === "number" && Number.isInteger(value)))) {
    return "Count";
  } else {
    (() => { throw new Error(`Unexpected value: ${value}`); })();
  }
  return null;
}
