// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/unassign_material_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_style_unassign_representation_styles from "../../api/style/unassign_representation_styles.js";
import * as util_element from "../../util/element.js";

export function unassignMaterialStyle(file: ifcopenshell.File, material: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance): void {
  const settings: any = ({ "material": material, "style": style, "context": context });
  for (const definition of settings["material"].HasRepresentation) {
    for (const representation of definition.Representations) {
      if (!(representation.isA("IfcStyledRepresentation"))) {
        continue;
      }
      if ((representation.ContextOfItems !== settings["context"])) {
        continue;
      }
      for (const item of representation.Items) {
        if (!(item.isA("IfcStyledItem"))) {
          continue;
        }
        const styles = [];
        for (const s of item.Styles) {
          if ((s === settings["style"])) {
            continue;
          }
          if (s.isA("IfcPresentationStyleAssignment")) {
            if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(s.Styles, [settings["style"]])) {
              continue;
            }
          }
          styles.push(s);
        }
        if (!(styles.length > 0)) {
          file.remove(item);
        } else if ((styles.length !== item.Styles.length)) {
          item.Styles = styles;
        }
      }
      if (!(representation.Items.length > 0)) {
        file.remove(representation);
      }
    }
    if (!(definition.Representations.length > 0)) {
      file.remove(definition);
    }
  }
  const materialConstituentsNames = [];
  for (const inverse of file.getInverse(settings["material"])) {
    if ((inverse.isA("IfcMaterialConstituent") && inverse.Name)) {
      materialConstituentsNames.push(inverse.Name);
    }
  }
  if (!(materialConstituentsNames.length > 0)) {
    return null;
  }
  const elements = util_element.getElementsByMaterial(file, settings["material"]);
  let shapeAspects = [];
  for (const element of elements) {
    shapeAspects.push(...util_element.getShapeAspects(element));
  }
  for (const shapeAspect of shapeAspects) {
    if (!materialConstituentsNames.includes(shapeAspect.Name)) {
      continue;
    }
    for (const rep of shapeAspect.ShapeRepresentations) {
      api_style_unassign_representation_styles.unassignRepresentationStyles(file, rep, [settings["style"]]);
    }
  }
}
