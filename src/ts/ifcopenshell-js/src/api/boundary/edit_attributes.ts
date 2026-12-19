// Transpiled from src/ifcopenshell-python/ifcopenshell/api/boundary/edit_attributes.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editAttributes(file: ifcopenshell.File, entity: ifcopenshell.EntityInstance, relatingSpace: ifcopenshell.EntityInstance, relatedBuildingElement: ifcopenshell.EntityInstance, options: { parentBoundary?: ifcopenshell.EntityInstance | null; correspondingBoundary?: ifcopenshell.EntityInstance | null; physicalOrVirtual?: string; internalOrExternal?: string; } = {}): void {
  let { parentBoundary = null, correspondingBoundary = null, physicalOrVirtual = "NOTDEFINED", internalOrExternal = "NOTDEFINED", } = options;
  entity.RelatingSpace = relatingSpace;
  entity.RelatedBuildingElement = relatedBuildingElement;
  if (("ParentBoundary" in Object(entity))) {
    entity.ParentBoundary = parentBoundary;
  }
  if (("CorrespondingBoundary" in Object(entity))) {
    entity.CorrespondingBoundary = correspondingBoundary;
  }
  entity.PhysicalOrVirtualBoundary = physicalOrVirtual;
  entity.InternalOrExternalBoundary = internalOrExternal;
}
