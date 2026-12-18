// Transpiled from src/ifcopenshell-python/ifcopenshell/api/sequence/edit_task.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editTask(file: ifcopenshell.File, task: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    (task[name] = value);
  }
}
