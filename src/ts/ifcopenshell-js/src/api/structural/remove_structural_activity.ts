// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/remove_structural_activity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_remove_product from "../../api/root/remove_product.js";

export function removeStructuralActivity(file: ifcopenshell.File, activity: ifcopenshell.EntityInstance): void {
  api_root_remove_product.removeProduct(file, activity);
}
