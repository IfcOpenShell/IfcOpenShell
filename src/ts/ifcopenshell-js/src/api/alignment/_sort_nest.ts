// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_sort_nest.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function _sortNest(nest: ifcopenshell.EntityInstance, key: any): ifcopenshell.EntityInstance {
  nest.RelatedObjects = [...nest.RelatedObjects].sort((a: any, b: any) => (key)(a) - (key)(b));
  return nest;
}
