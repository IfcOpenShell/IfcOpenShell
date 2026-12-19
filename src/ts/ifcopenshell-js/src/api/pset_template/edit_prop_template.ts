// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset_template/edit_prop_template.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editPropTemplate(file: ifcopenshell.File, propTemplate: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  let enumValues: any, enumerators: any, measureType: any, name: any, value: any;
  enumValues = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "Enumerators");
  if (enumValues?.length > 0) {
    name = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "Name");
    const propName = (name || ("Name" in Object(propTemplate) ? propTemplate["Name"] : null) || "Unnamed");
    measureType = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(attributes, "PrimaryMeasureType");
    const primaryMeasureType = (measureType || ("PrimaryMeasureType" in Object(propTemplate) ? propTemplate["PrimaryMeasureType"] : null) || "IfcLabel");
    const enumEntities = enumValues.map((v: any) => (file.create(primaryMeasureType, [v])));
    if ((enumerators = propTemplate.Enumerators)) {
      enumerators.Name = propName;
      enumerators.EnumerationValues = enumEntities;
    } else {
      propTemplate.Enumerators = file.create("IfcPropertyEnumeration", [propName, enumEntities]);
    }
  }
  if (Object.hasOwn(attributes as object, "Enumerators")) {
    delete attributes["Enumerators"];
  }
  for ([name, value] of Object.entries<any>(attributes)) {
    (propTemplate[name] = value);
  }
}
