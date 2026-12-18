// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset_template/remove_pset_template.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removePsetTemplate(file: ifcopenshell.File, psetTemplate: ifcopenshell.EntityInstance): void {
  util_element.removeDeep2(file, psetTemplate);
}
