// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/remove_application.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeApplication(file: ifcopenshell.File, application: ifcopenshell.EntityInstance): void {
  file.remove(application);
}
