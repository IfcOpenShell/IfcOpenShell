// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_load.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_remove_product from "../../api/root/remove_product.js";

export function removeStructuralLoad(file: ifcopenshell.File, structuralLoad: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(structuralLoad)) {
    if ((inverse.isA("IfcStructuralActivity") && (inverse.AppliedLoad === structuralLoad))) {
      api_root_remove_product.removeProduct(file, inverse);
    }
  }
  file.remove(structuralLoad);
}
