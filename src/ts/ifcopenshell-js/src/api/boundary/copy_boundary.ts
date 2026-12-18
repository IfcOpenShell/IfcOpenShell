// Transpiled from src/ifcopenshell-python/ifcopenshell/api/boundary/copy_boundary.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function copyBoundary(file: ifcopenshell.File, boundary: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const result = util_element.copy(file, boundary);
  if (result.ConnectionGeometry) {
    result.ConnectionGeometry = util_element.copyDeep(file, result.ConnectionGeometry);
  }
  return result;
}
