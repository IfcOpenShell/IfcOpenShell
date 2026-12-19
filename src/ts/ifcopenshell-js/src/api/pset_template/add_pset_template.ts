// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset_template/add_pset_template.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addPsetTemplate(file: ifcopenshell.File, options: { name?: string; templateType?: string; applicableEntity?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = "New_Pset", templateType = "PSET_TYPEDRIVENOVERRIDE", applicableEntity = "IfcObject,IfcTypeObject", } = options;
  return file.create("IfcPropertySetTemplate", { GlobalId: ifcopenshell.guid.new(), Name: name, TemplateType: templateType, ApplicableEntity: applicableEntity });
}
