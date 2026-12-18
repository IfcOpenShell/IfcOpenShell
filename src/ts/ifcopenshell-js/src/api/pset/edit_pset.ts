// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/edit_pset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";
import * as util_element from "../../util/element.js";
import * as util_pset from "../../util/pset.js";

export const _NO_UNIT: any = ({});

export function editPset(file: ifcopenshell.File, pset: ifcopenshell.EntityInstance, options: { name?: string; properties?: { [key: string]: any } | null; psetTemplate?: ifcopenshell.EntityInstance | null; shouldPurge?: boolean; } = {}): void {
  let { name = null, properties = null, psetTemplate = null, shouldPurge = true, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(pset, name, ((Object.keys(properties ?? {}).length > 0) ? properties : ({  })), psetTemplate, shouldPurge); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(pset: ifcopenshell.EntityInstance, name: string, properties: { [key: string]: any }, psetTemplate: ifcopenshell.EntityInstance | null, shouldPurge: boolean): void {
    properties = ({ ...properties });
    this.updatePsetName(pset, name);
    psetTemplate = this.loadPsetTemplate(pset, psetTemplate);
    const existingProps = this.updateExistingProperties(pset, properties, psetTemplate, shouldPurge);
    const newProps = this.addNewProperties(properties, psetTemplate, shouldPurge);
    this.assignNewProperties(pset, [...existingProps, ...newProps]);
  }

  updatePsetName(pset: ifcopenshell.EntityInstance, name: string): void {
    if (name) {
      pset.Name = name;
    }
  }

  loadPsetTemplate(pset: ifcopenshell.EntityInstance, psetTemplate: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance | null {
    if (psetTemplate) {
      return psetTemplate;
    }
    const psetqto = util_pset.getTemplate(this.file.schemaIdentifier());
    return psetqto.getByName(pset.Name);
  }

  _shouldUpdateProp(prop: ifcopenshell.EntityInstance, properties: { [key: string]: any }): boolean {
    return Object.hasOwn(properties as object, prop.Name);
  }

  _tryPurge(prop: ifcopenshell.EntityInstance, properties: { [key: string]: any }, shouldPurge: boolean): boolean {
    if (!(shouldPurge)) {
      return false;
    }
    delete properties[prop.Name];
    this.file.remove(prop);
    return true;
  }

  updateExistingProperties(pset: ifcopenshell.EntityInstance, properties: { [key: string]: any }, psetTemplate: ifcopenshell.EntityInstance | null, shouldPurge: boolean): Array<ifcopenshell.EntityInstance> {
    const existingProps = [];
    for (let prop of this.getProperties(pset)) {
      if (!(this._shouldUpdateProp(prop, properties))) {
        existingProps.push(prop);
        continue;
      }
      if ((this.file.getTotalInverses(prop) > 1)) {
        continue;
      }
      if (prop.isA("IfcPropertyEnumeratedValue")) {
        prop = this.updateExistingPropEnum(prop, properties, psetTemplate, shouldPurge);
        if (prop) {
          existingProps.push(prop);
        }
      } else if (prop.isA("IfcPropertySingleValue")) {
        prop = this.updateExistingPropSingleValue(prop, properties, psetTemplate, shouldPurge);
        if (prop) {
          existingProps.push(prop);
        }
      } else {
        throw new Error(`Updating '${prop.isA()}' properties is not supported yet`);
      }
    }
    return existingProps;
  }

  updateExistingPropEnum(prop: ifcopenshell.EntityInstance, properties: { [key: string]: any }, psetTemplate: ifcopenshell.EntityInstance | null, shouldPurge: boolean): ifcopenshell.EntityInstance | null {
    let enumValues: any, primaryMeasureType: any, reference: any, unit: any, valueEnumValues: any;
    let value = properties[prop.Name];
    [unit, value] = Usecase.unpackUnitValue(value);
    if ((Array.isArray(value) || Array.isArray(value))) {
      const selVals = [];
      if (!(value.length > 0)) {
        if (this._tryPurge(prop, properties, shouldPurge)) {
          return null;
        }
      }
      if ((reference = prop.EnumerationReference)) {
        primaryMeasureType = reference.EnumerationValues[0].isA();
      } else if ((enumValues = prop.EnumerationValues)?.length > 0) {
        primaryMeasureType = enumValues[0].isA();
      } else {
        primaryMeasureType = this.getPrimaryMeasureType(prop.Name, psetTemplate, { newValue: value[0] });
        if (!(primaryMeasureType)) throw new Error(`Couldn't find primary measure type for the prop value: '${value[0]}'.`);
      }
      for (const val of value) {
        const ifcVal = this.file.create(primaryMeasureType, [val]);
        selVals.push(ifcVal);
      }
      prop.EnumerationValues = ((t: any) => ((t?.length ?? 0) > 0) ? t : null)((Array.from<any>(selVals) as any));
    } else if (((value instanceof ifcopenshell.EntityInstance) && value.isA("IfcPropertyEnumeratedValue"))) {
      if (((valueEnumValues = value.EnumerationValues) == null)) {
        if (this._tryPurge(prop, properties, shouldPurge)) {
          return null;
        }
      }
      prop.EnumerationValues = valueEnumValues;
      const valueReference = value.EnumerationReference;
      let propReference = prop.EnumerationReference;
      if ((valueReference == null)) {
        if (propReference) {
          util_element.removeDeep2(this.file, propReference);
        }
        prop.EnumerationReference = null;
      } else if ((propReference == null)) {
        propReference = util_element.copyDeep(this.file, valueReference);
        prop.EnumerationReference = propReference;
      } else {
        propReference.Name = valueReference.Name;
        propReference.EnumerationValues = valueReference.EnumerationValues;
        propReference.Unit = valueReference.Unit;
      }
    } else {
      throw new Error(`Value "${properties[prop.Name]}" is not a valid value for enum property ${prop.Name}.`);
    }
    if ((unit !== _NO_UNIT)) {
      prop.Unit = unit;
    }
    delete properties[prop.Name];
    return prop;
  }

  updateExistingPropSingleValue(prop: ifcopenshell.EntityInstance, properties: { [key: string]: any }, psetTemplate: ifcopenshell.EntityInstance | null, shouldPurge: boolean): ifcopenshell.EntityInstance | null {
    let unit: any;
    let value = properties[prop.Name];
    [unit, value] = Usecase.unpackUnitValue(value);
    if ((value == null)) {
      if (this._tryPurge(prop, properties, shouldPurge)) {
        return null;
      }
      prop.NominalValue = null;
    } else if ((value instanceof ifcopenshell.EntityInstance)) {
      prop.NominalValue = value;
    } else {
      const primaryMeasureType = this.getPrimaryMeasureType(prop.Name, psetTemplate, { oldValue: prop.NominalValue, newValue: value });
      value = this.castValueToPrimaryMeasureType(value, primaryMeasureType);
      prop.NominalValue = this.file.create(primaryMeasureType, [value]);
    }
    if ((unit !== _NO_UNIT)) {
      prop.Unit = unit;
    }
    delete properties[prop.Name];
    return prop;
  }

  addNewProperties(properties: { [key: string]: any }, psetTemplate: ifcopenshell.EntityInstance | null, shouldPurge: boolean): Array<ifcopenshell.EntityInstance> {
    let newProperties: any, nominalValue: any, propTemplate: any, unit: any;
    newProperties = [];
    for (let [name, value] of Object.entries<any>(properties)) {
      if (((value == null) && shouldPurge)) {
        continue;
      }
      [unit, value] = Usecase.unpackUnitValue(value);
      if ((value instanceof ifcopenshell.EntityInstance)) {
        if (value.isA("IfcProperty")) {
          newProperties.push(value);
        } else if (!((value.declaration().asEntity() !== null))) {
          const kwargs: any = ({ "Name": name, "NominalValue": value });
          if (((unit != null) && (unit !== _NO_UNIT))) {
            kwargs["Unit"] = unit;
          }
          newProperties.push(this.file.create("IfcPropertySingleValue", { ...kwargs }));
        } else {
          throw new Error(`${value.isA()} cannot be assigned to the property set '${name}'`);
        }
      } else if ((Array.isArray(value) || Array.isArray(value))) {
        if (!(value.length > 0)) {
          continue;
        }
        loop363: {
          for (propTemplate of psetTemplate.HasPropertyTemplates) {
            if ((propTemplate.Name !== name)) {
              continue;
            }
            if ((propTemplate.TemplateType === "P_LISTVALUE")) {
              const ifcClass = ("PrimaryMeasureType" in Object(propTemplate) ? propTemplate["PrimaryMeasureType"] : null);
              if ((ifcClass == null)) {
                throw new Error(`pset template '${propTemplate.Name}' is missing PrimaryMeasureType`);
              }
              newProperties.push(this.file.create("IfcPropertyListValue", { Name: name, ListValues: value.map((v: any) => (this.file.create(ifcClass, [v]))), Unit: (((unit != null) && (unit !== _NO_UNIT)) ? unit : null) }));
              break loop363;
            } else if ((propTemplate.TemplateType === "P_ENUMERATEDVALUE")) {
              const propEnum = this.file.create("IFCPROPERTYENUMERATION", { Name: name, EnumerationValues: propTemplate.Enumerators.EnumerationValues, ...(((unit != null) && (unit !== _NO_UNIT)) ? ({ "Unit": unit }) : ({  })) });
              const propEnumValue = this.file.create("IFCPROPERTYENUMERATEDVALUE", { Name: name, EnumerationValues: (Array.from<any>(Array.from<any>(value).map((v: any) => (this.file.create(propTemplate.PrimaryMeasureType, [v])))) as any), EnumerationReference: propEnum });
              newProperties.push(propEnumValue);
              break loop363;
            }
            throw new Error(`Template type '${propTemplate.TemplateType}' is not supported yet`);
          }
          throw new Error(`No template found for property '${name}'`);
        }
      } else {
        const primaryMeasureType = this.getPrimaryMeasureType(name, psetTemplate, { newValue: value });
        if ((value == null)) {
          nominalValue = value;
        } else {
          value = this.castValueToPrimaryMeasureType(value, primaryMeasureType);
          nominalValue = this.file.create(primaryMeasureType, [value]);
        }
        const args: any = ({ "Name": name, "NominalValue": nominalValue });
        if (((unit != null) && (unit !== _NO_UNIT))) {
          args["Unit"] = unit;
        }
        newProperties.push(this.file.create("IfcPropertySingleValue", { ...args }));
      }
    }
    return newProperties;
  }

  assignNewProperties(pset: ifcopenshell.EntityInstance, props: Array<ifcopenshell.EntityInstance>): void {
    if (("HasProperties" in Object(pset))) {
      pset.HasProperties = props;
    } else if (("Properties" in Object(pset))) {
      pset.Properties = props;
    } else if (pset.isA("IfcMaterialProperties")) {
      pset.ExtendedProperties = props;
    }
  }

  getProperties(pset: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
    let props: any;
    if (((props = ("HasProperties" in Object(pset) ? pset["HasProperties"] : undefined)) !== undefined)) {
      return (props ?? []);
    } else if (((props = ("Properties" in Object(pset) ? pset["Properties"] : undefined)) !== undefined)) {
      return (props ?? []);
    } else if (((props = ("ExtendedProperties" in Object(pset) ? pset["ExtendedProperties"] : undefined)) !== undefined)) {
      return (props ?? []);
    }
    throw new Error(`'${pset}' is not a valid pset`);
  }

  getPrimaryMeasureType(name: string, psetTemplate: ifcopenshell.EntityInstance | null, options: { oldValue?: ifcopenshell.EntityInstance | null; newValue?: any; } = {}): string | null {
    let { oldValue = null, newValue = null, } = options;
    if (oldValue) {
      return oldValue.isA();
    }
    if (psetTemplate) {
      for (const propTemplate of psetTemplate.HasPropertyTemplates) {
        if ((propTemplate.Name !== name)) {
          continue;
        }
        return (propTemplate.PrimaryMeasureType || "IfcLabel");
      }
    }
    if ((newValue instanceof ifcopenshell.EntityInstance)) {
      return newValue.isA();
    } else if ((newValue != null)) {
      if ((typeof newValue === "string")) {
        return "IfcLabel";
      } else if (((typeof newValue === "number" && !Number.isInteger(newValue)))) {
        return "IfcReal";
      } else if ((typeof newValue === "boolean")) {
        return "IfcBoolean";
      } else if (((typeof newValue === "number" && Number.isInteger(newValue)))) {
        return "IfcInteger";
      } else if ((newValue instanceof temporal.Temporal.PlainDateTime)) {
        return "IfcDateTime";
      } else if (((newValue instanceof temporal.Temporal.PlainDate || newValue instanceof temporal.Temporal.PlainDateTime))) {
        return "IfcDate";
      }
    }
    return null;
  }

  castValueToPrimaryMeasureType(value: any, primaryMeasureType: any): any {
    const typeStr = this.file.create(primaryMeasureType).attributeType(0);
    const typeFn: any = ({ "AGGREGATE OF DOUBLE": Array.from, "AGGREGATE OF INT": Array.from, "AGGREGATE OF ENTITY INSTANCE": Array.from, "BINARY": ((v: any) => v), "LOGICAL": String, "BOOL": Boolean, "INT": ((v: any) => Math.trunc(Number(v))), "DOUBLE": Number, "STRING": String })[typeStr];
    if ((typeStr === "AGGREGATE OF DOUBLE")) {
      return Array.from<any>(value).map((i: any) => (Number(i)));
    } else if ((typeStr === "AGGREGATE OF INT")) {
      return Array.from<any>(value).map((i: any) => (Math.trunc(Number(i))));
    } else if (((value instanceof temporal.Temporal.PlainDate || value instanceof temporal.Temporal.PlainDateTime) || value instanceof temporal.Temporal.PlainDateTime)) {
      return value.toString();
    }
    return typeFn(value);
  }

  static unpackUnitValue(valueCandidate: any): [any, any] {
    if ((valueCandidate == null)) {
      return [null, null];
    }
    if (((valueCandidate !== null && Object.getPrototypeOf(valueCandidate) === Object.prototype))) {
      return [((d: any, k: any) => (k in Object(d) ? d[k] : _NO_UNIT))(valueCandidate, "Unit"), valueCandidate["NominalValue"]];
    }
    return [_NO_UNIT, valueCandidate];
  }

}
