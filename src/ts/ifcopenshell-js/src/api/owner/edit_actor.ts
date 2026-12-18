// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/edit_actor.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editActor(file: ifcopenshell.File, actor: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (actor[name] = value);
  }
}
