// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_actor.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeDeep2 } from "../../util/element.js";

export function removeActor(file: ifcopenshell.File, actor: ifcopenshell.EntityInstance): void {
  const history = actor.OwnerHistory;
  file.remove(actor);
  if (history) {
    removeDeep2(file, history);
  }
}
