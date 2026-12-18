// Transpiled from src/ifcopenshell-python/ifcopenshell/api/unit/edit_named_unit.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editNamedUnit(file: ifcopenshell.File, unit: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  for (const [name, value] of Object.entries<any>(attributes)) {
    if ((name === "Dimensions")) {
      const dimensions = unit.Dimensions;
      if ((file.getTotalInverses(dimensions) > 1)) {
        unit.Dimensions = file.create("IfcDimensionalExponents", [...value]);
      } else {
        for (const [i, exponent] of Array.from<any>(value).entries()) {
          dimensions.set(i, exponent);
        }
      }
      continue;
    }
    (unit[name] = value);
  }
}
