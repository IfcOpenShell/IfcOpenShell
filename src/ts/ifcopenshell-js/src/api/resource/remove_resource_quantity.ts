// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/remove_resource_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeResourceQuantity(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance): void {
  const oldQuantity = resource.BaseQuantity;
  resource.BaseQuantity = null;
  if (oldQuantity) {
    util_element.removeDeep2(file, oldQuantity);
  }
}
