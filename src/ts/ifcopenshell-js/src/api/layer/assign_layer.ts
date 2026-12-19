// Transpiled from src/ifcopenshell-python/ifcopenshell/api/layer/assign_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function assignLayer(file: ifcopenshell.File, items: Array<ifcopenshell.EntityInstance>, layer: ifcopenshell.EntityInstance): void {
  let assignedItems: any;
  assignedItems = new Set<any>((layer.AssignedItems ?? []));
  const itemsSet = new Set<any>(items);
  if (itemsSet.isSubsetOf(assignedItems)) {
    return null;
  }
  layer.AssignedItems = Array.from<any>(new Set<any>([...assignedItems, ...itemsSet]));
}
