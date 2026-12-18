// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset_template/add_prop_template.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_pset from "../../util/pset.js";

export function addPropTemplate(file: ifcopenshell.File, psetTemplate: ifcopenshell.EntityInstance, options: { name?: string; description?: string; templateType?: string; primaryMeasureType?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "NewProperty", description = null, templateType = null, primaryMeasureType = null, } = options;
  const assumedPsetType = (util_pset.getPsetTemplateType(psetTemplate) || "PSET");
  if ((templateType == null)) {
    templateType = ((assumedPsetType === "QTO") ? "Q_LENGTH" : "P_SINGLEVALUE");
  }
  if ((assumedPsetType === "PSET")) {
    if ((primaryMeasureType == null)) {
      primaryMeasureType = "IfcLabel";
    }
  } else {
    primaryMeasureType = null;
  }
  const propTemplate = file.create("IfcSimplePropertyTemplate", { ...({ "GlobalId": ifcopenshell.guid.new(), "Name": name, "Description": description, "PrimaryMeasureType": primaryMeasureType, "TemplateType": templateType, "AccessState": "READWRITE", "Enumerators": null }) });
  const hasPropertyTemplates = Array.from<any>((psetTemplate.HasPropertyTemplates ?? []));
  hasPropertyTemplates.push(propTemplate);
  hasPropertyTemplates.sort((a: any, b: any) => { const x = (((pt: any) => pt.Name))(a), y = (((pt: any) => pt.Name))(b); return x < y ? -1 : x > y ? 1 : 0; });
  psetTemplate.HasPropertyTemplates = hasPropertyTemplates;
  return propTemplate;
}
