// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/unassign_representation_styles.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function unassignRepresentationStyles(file: ifcopenshell.File, shapeRepresentation: ifcopenshell.EntityInstance, styles: Array<ifcopenshell.EntityInstance>, options: { shouldUsePresentationStyleAssignment?: boolean; } = {}): void {
  let { shouldUsePresentationStyleAssignment = false, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(shapeRepresentation, styles, shouldUsePresentationStyleAssignment); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(shapeRepresentation: ifcopenshell.EntityInstance, styles: Array<ifcopenshell.EntityInstance>, shouldUsePresentationStyleAssignment: boolean): void {
    if (!(styles.length > 0)) {
      return null;
    }
    const useStyleAssignment = ((this.file.schema() === "IFC2X3") || shouldUsePresentationStyleAssignment);
    for (const element of this.file.traverse(shapeRepresentation, -1)) {
      if (!(element.isA("IfcShapeRepresentation"))) {
        continue;
      }
      for (let item of element.Items) {
        if (!(item.isA("IfcGeometricRepresentationItem"))) {
          continue;
        }
        if (!(item.StyledByItem.length > 0)) {
          continue;
        }
        item = item.StyledByItem[0];
        if (useStyleAssignment) {
          for (const style_ of item.Styles) {
            if (style_.isA("IfcPresentationStyleAssignment")) {
              this.removeStyles(style_, styles);
            }
          }
        }
        this.removeStyles(item, styles);
      }
    }
  }

  removeStyles(item: ifcopenshell.EntityInstance, removedStyles: Array<ifcopenshell.EntityInstance>): void {
    const styles = item.Styles.filter((s: any) => !removedStyles.includes(s));
    if (!(styles.length > 0)) {
      this.file.remove(item);
    } else if ((styles.length !== item.Styles.length)) {
      item.Styles = styles;
    }
  }

}
