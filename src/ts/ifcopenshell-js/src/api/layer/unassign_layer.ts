// Transpiled from src/ifcopenshell-python/ifcopenshell/api/layer/unassign_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function unassignLayer(file: ifcopenshell.File, items: Array<ifcopenshell.EntityInstance>, layer: ifcopenshell.EntityInstance): void {
  const assignedItems = ((t: any) => ((t?.size ?? 0) > 0) ? t : new Set<any>())(new Set<any>(layer.AssignedItems));
  const itemsSet = new Set<any>(items);
  if (!(itemsSet.isSubsetOf(assignedItems))) {
    return null;
  }
  const remainingItems = Array.from<any>(((other: Set<any>) => new Set<any>([...assignedItems].filter((v: any) => !other.has(v))))(new Set<any>(itemsSet)));
  if (remainingItems.length > 0) {
    layer.AssignedItems = remainingItems;
  } else {
    file.remove(layer);
  }
}
