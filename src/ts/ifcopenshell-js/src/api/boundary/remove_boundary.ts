// Transpiled from src/ifcopenshell-python/ifcopenshell/api/boundary/remove_boundary.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeBoundary(file: ifcopenshell.File, boundary: ifcopenshell.EntityInstance): void {
  const geometry = boundary.ConnectionGeometry;
  if (geometry) {
    boundary.ConnectionGeometry = null;
    util_element.removeDeep2(file, geometry);
  }
  const history = boundary.OwnerHistory;
  file.remove(boundary);
  if (history) {
    util_element.removeDeep2(file, history);
  }
}
