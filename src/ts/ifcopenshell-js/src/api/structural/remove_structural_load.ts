// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_load.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeProduct } from "../../api/root/remove_product.js";

export function removeStructuralLoad(file: ifcopenshell.File, structuralLoad: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(structuralLoad)) {
    if ((inverse.isA("IfcStructuralActivity") && (inverse.AppliedLoad === structuralLoad))) {
      removeProduct(file, inverse);
    }
  }
  file.remove(structuralLoad);
}
