// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/remove_styled_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function removeStyledRepresentation(file: ifcopenshell.File, representation: ifcopenshell.EntityInstance): void {
  for (const inverse of file.getInverse(representation)) {
    if ((inverse.isA("IfcMaterialDefinitionRepresentation") && (inverse.Representations.length === 1))) {
      file.remove(inverse);
    }
  }
  for (const item of representation.Items) {
    if ((item.isA("IfcStyledItem") && (file.getTotalInverses(item) === 1))) {
      for (const style of item.Styles) {
        if (style.isA("IfcPresentationStyleAssignment")) {
          file.remove(style);
        }
      }
      file.remove(item);
    }
  }
  file.remove(representation);
}
