// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/assign_system.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignGroup } from "../../api/group/assign_group.js";
import { isAssignable } from "../../util/system.js";

export function assignSystem(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, system: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  for (const product of products) {
    if (!(isAssignable(product, system))) {
      throw new Error(`You cannot assign an ${product.isA()} to an ${system.isA()}`);
    }
  }
  return assignGroup(file, products, system);
}
