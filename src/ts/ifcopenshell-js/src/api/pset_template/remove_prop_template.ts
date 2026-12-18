// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset_template/remove_prop_template.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removePropTemplate(file: ifcopenshell.File, propTemplate: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(propTemplate)) {
    if ((inverse.HasPropertyTemplates.length > 1)) {
      const hasPropertyTemplates = Array.from<any>(inverse.HasPropertyTemplates);
      ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(hasPropertyTemplates, hasPropertyTemplates.indexOf(propTemplate));
      inverse.HasPropertyTemplates = hasPropertyTemplates;
    }
  }
  util_element.removeDeep2(file, propTemplate);
}
