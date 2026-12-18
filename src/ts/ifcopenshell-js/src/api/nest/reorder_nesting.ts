// Transpiled from src/ifcopenshell-python/ifcopenshell/api/nest/reorder_nesting.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function reorderNesting(file: ifcopenshell.File, item: ifcopenshell.EntityInstance, options: { oldIndex?: number; newIndex?: number; } = {}): void {
  let { oldIndex = 0, newIndex = 0, } = options;
  if (!(item.Nests.length > 0)) {
    return null;
  }
  const nestingSet = item.Nests[0];
  if (!(oldIndex)) {
    oldIndex = nestingSet.RelatedObjects.indexOf(item);
  }
  const items = Array.from<any>((nestingSet["RelatedObjects"] ?? []));
  items.splice(newIndex, 0, items.splice(oldIndex, 1)[0]);
  (nestingSet["RelatedObjects"] = items);
}
