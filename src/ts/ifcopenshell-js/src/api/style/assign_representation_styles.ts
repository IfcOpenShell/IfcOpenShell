// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/assign_representation_styles.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function assignRepresentationStyles(file: ifcopenshell.File, shapeRepresentation: ifcopenshell.EntityInstance, styles: Array<ifcopenshell.EntityInstance>, options: { replacePreviousSameTypeStyle?: boolean; shouldUsePresentationStyleAssignment?: boolean; } = {}): Array<ifcopenshell.EntityInstance> {
  let { replacePreviousSameTypeStyle = true, shouldUsePresentationStyleAssignment = false, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(shapeRepresentation, styles, replacePreviousSameTypeStyle, shouldUsePresentationStyleAssignment);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  results!: Array<ifcopenshell.EntityInstance>;
  execute(shapeRepresentation: ifcopenshell.EntityInstance, styles: any, replacePreviousSameTypeStyle: boolean, shouldUsePresentationStyleAssignment: boolean): Array<ifcopenshell.EntityInstance> {
    let style: any, style_: any, styleAssignment: any;
    if (!(styles.length > 0)) {
      return [];
    }
    styles = [...styles];
    this.results = [];
    const useStyleAssignment = ((this.file.schema() === "IFC2X3") || shouldUsePresentationStyleAssignment);
    style = null;
    for (const element of this.file.traverse(shapeRepresentation, -1)) {
      if (!(element.isA("IfcShapeModel"))) {
        continue;
      }
      for (const item of element.Items) {
        if ((!(item.isA("IfcGeometricRepresentationItem")) && !(item.isA("IfcTopologicalRepresentationItem")))) {
          continue;
        }
        if (styles.length > 0) {
          style = styles.shift();
        }
        if (!((style != null))) throw new Error("AssertionError: style is not None");
        const name = style.Name;
        const currentStyleType = style.isA();
        const prevStyledItem = (Array.from<any>(item.StyledByItem)[0] ?? null);
        styleAssignment = null;
        if ((prevStyledItem == null)) {
          if (useStyleAssignment) {
            styleAssignment = this.file.create("IfcPresentationStyleAssignment", [[style]]);
            this.results.push(this.file.create("IfcStyledItem", [item, [styleAssignment], name]));
          } else {
            this.results.push(this.file.create("IfcStyledItem", [item, [style], name]));
          }
          continue;
        }
        if (replacePreviousSameTypeStyle) {
          this.removeSameTypeStyles(prevStyledItem, currentStyleType, false);
          for (style_ of prevStyledItem.Styles) {
            if (style_.isA("IfcPresentationStyleAssignment")) {
              if ((useStyleAssignment && (styleAssignment == null))) {
                styleAssignment = style_;
                this.removeSameTypeStyles(styleAssignment, currentStyleType, false);
              } else {
                this.removeSameTypeStyles(style_, currentStyleType, true);
              }
            }
          }
          if (useStyleAssignment) {
            if (styleAssignment) {
              styleAssignment.Styles = [...styleAssignment.Styles, ...[style]];
            } else {
              styleAssignment = this.file.create("IfcPresentationStyleAssignment", [[style]]);
              prevStyledItem.Styles = [...prevStyledItem.Styles, ...[styleAssignment]];
            }
          } else {
            prevStyledItem.Styles = [...prevStyledItem.Styles, ...[style]];
          }
          continue;
        }
        const assignedStyles = [];
        for (style_ of prevStyledItem.Styles) {
          if (style_.isA("IfcPresentationStyleAssignment")) {
            if ((styleAssignment == null)) {
              styleAssignment = style_;
            }
            assignedStyles.push(...(style_.Styles as any));
          } else {
            assignedStyles.push(style_);
          }
        }
        if (assignedStyles.includes(style)) {
          continue;
        }
        if (useStyleAssignment) {
          if ((styleAssignment != null)) {
            styleAssignment.Styles = [...styleAssignment.Styles, ...[style]];
          } else {
            styleAssignment = this.file.create("IfcPresentationStyleAssignment", [[style]]);
            prevStyledItem.Styles = [...prevStyledItem.Styles, ...[styleAssignment]];
          }
        } else {
          prevStyledItem.Styles = [...prevStyledItem.Styles, ...[style]];
        }
      }
    }
    return this.results;
  }

  removeSameTypeStyles(styleItem: ifcopenshell.EntityInstance, currentStyleType: string, removeItem: boolean): void {
    const styles = styleItem.Styles.filter((s: any) => (s.isA() !== currentStyleType));
    if ((removeItem && !(styles.length > 0))) {
      this.file.remove(styleItem);
    } else {
      styleItem.Styles = styles;
    }
  }

}
