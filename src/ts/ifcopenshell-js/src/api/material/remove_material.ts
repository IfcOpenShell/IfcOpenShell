// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/remove_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeMaterial(file: ifcopenshell.File, material: ifcopenshell.EntityInstance): void {
  let props: any;
  const inverseElements = file.getInverse(material);
  file.remove(material);
  for (const inverse of inverseElements) {
    if (inverse.isA("IfcMaterialConstituent")) {
      file.remove(inverse);
    } else if (inverse.isA("IfcMaterialLayer")) {
      file.remove(inverse);
    } else if (inverse.isA("IfcMaterialProfile")) {
      file.remove(inverse);
    } else if (inverse.isA("IfcRelAssociatesMaterial")) {
      const history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcMaterialProperties")) {
      if ((file.schema() !== "IFC2X3")) {
        props = inverse.Properties;
      } else {
        props = ("ExtendedProperties" in Object(inverse) ? inverse["ExtendedProperties"] : null);
      }
      props = (props ?? []);
      for (const prop of props) {
        file.remove(prop);
      }
      file.remove(inverse);
    } else if (inverse.isA("IfcMaterialDefinitionRepresentation")) {
      for (const representation of inverse.Representations) {
        for (const item of representation.Items) {
          file.remove(item);
        }
        file.remove(representation);
      }
      file.remove(inverse);
    }
  }
}
