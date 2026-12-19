// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/add_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addStyle(file: ifcopenshell.File, options: { name?: string; ifcClass?: any; } = {}): ifcopenshell.EntityInstance {
  let { name = null, ifcClass = "IfcSurfaceStyle", } = options;
  const kwargs: any = ({ "Name": name });
  if ((ifcClass === "IfcSurfaceStyle")) {
    kwargs["Side"] = "BOTH";
  }
  return file.create(ifcClass, { ...kwargs });
}
