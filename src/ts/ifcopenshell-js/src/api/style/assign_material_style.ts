// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/assign_material_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_style_assign_representation_styles from "../../api/style/assign_representation_styles.js";
import * as util_element from "../../util/element.js";

export function assignMaterialStyle(file: ifcopenshell.File, material: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance, options: { shouldUsePresentationStyleAssignment?: boolean; } = {}): void {
  let { shouldUsePresentationStyleAssignment = false, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(material, style, context, shouldUsePresentationStyleAssignment); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  item_style!: ifcopenshell.EntityInstance;
  execute(material: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance, shouldUsePresentationStyleAssignment: boolean): void {
    this.item_style = style;
    if (((this.file.schema() === "IFC2X3") || shouldUsePresentationStyleAssignment)) {
      this.item_style = this.file.create("IfcPresentationStyleAssignment", [[style]]);
    }
    if (material.HasRepresentation.length > 0) {
      this.modifyExistingDefinitionRepresentation(material, style, context);
    } else {
      this.createNewDefinitionRepresentation(material, style, context);
    }
    const materialConstituentsNames = [];
    for (const inverse of this.file.getInverse(material)) {
      if ((inverse.isA("IfcMaterialConstituent") && inverse.Name)) {
        materialConstituentsNames.push(inverse.Name);
      }
    }
    if (!(materialConstituentsNames.length > 0)) {
      return null;
    }
    const elements = util_element.getElementsByMaterial(this.file, material);
    let shapeAspects = [];
    for (const element of elements) {
      shapeAspects.push(...util_element.getShapeAspects(element));
    }
    for (const shapeAspect of shapeAspects) {
      if (!materialConstituentsNames.includes(shapeAspect.Name)) {
        continue;
      }
      for (const rep of shapeAspect.ShapeRepresentations) {
        api_style_assign_representation_styles.assignRepresentationStyles(this.file, rep, [this.item_style]);
      }
    }
  }

  modifyExistingDefinitionRepresentation(material: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance): void {
    let item: any;
    const definitionRepresentation = material.HasRepresentation[0];
    const representation = this.getStyledRepresentation(definitionRepresentation, context);
    if (representation) {
      const items = Array.from<any>(representation.Items);
      const newItems = [];
      const sameStyleItems = [];
      for (item of items) {
        if (!(item.isA("IfcStyledItem"))) {
          continue;
        }
        if (this.hasProposedStyle(item, style)) {
          return null;
        }
        if (this.hasSameStyleType(item, style)) {
          sameStyleItems.push(item);
        } else {
          newItems.push(item);
        }
      }
      const itemToReuse = (sameStyleItems.length > 0 ? sameStyleItems.shift() : null);
      newItems.push(this.createStyledItem(style, { reuseItem: itemToReuse }));
      representation.Items = newItems;
      for (item of sameStyleItems) {
        if ((this.file.getTotalInverses(item) === 0)) {
          this.file.remove(item);
        }
      }
    } else {
      const representations = Array.from<any>(definitionRepresentation.Representations);
      representations.push(this.createStyledRepresentation(style, context));
      definitionRepresentation.Representations = representations;
    }
  }

  hasProposedStyle(styledItem: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance): boolean {
    const styles = styledItem.Styles;
    if (styles.includes(style)) {
      return true;
    }
    if ((this.file.schema() !== "IFC4X3")) {
      for (const s of styles) {
        if (s.isA("IfcPresentationStyleAssignment")) {
          if (s.Styles.includes(style)) {
            return true;
          }
        }
      }
    }
    return false;
  }

  hasSameStyleType(styledItem: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance): boolean {
    const styleClass = style.isA();
    for (const s of styledItem.Styles) {
      const sClass = s.isA();
      if ((sClass === styleClass)) {
        return true;
      } else if ((sClass === "IfcPresentationStyleAssignment")) {
        for (const ss of s.Styles) {
          if ((ss.isA() === styleClass)) {
            return true;
          }
        }
      }
    }
    return false;
  }

  createNewDefinitionRepresentation(material: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance): void {
    const representation = this.createStyledRepresentation(style, context);
    this.file.create("IfcMaterialDefinitionRepresentation", { Representations: [representation], RepresentedMaterial: material });
  }

  getStyledRepresentation(definitionRepresentation: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    const representations = definitionRepresentation.Representations.filter((r: any) => (r.isA("IfcStyledRepresentation") && (r.ContextOfItems === context)));
    if (representations.length > 0) {
      return representations[0];
    }
    return null;
  }

  createStyledRepresentation(style: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    return this.file.create("IfcStyledRepresentation", { ContextOfItems: context, RepresentationIdentifier: context.ContextIdentifier, Items: [this.createStyledItem(style)] });
  }

  createStyledItem(style: ifcopenshell.EntityInstance, options: { reuseItem?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
    let { reuseItem = null, } = options;
    if ((reuseItem == null)) {
      return this.file.create("IfcStyledItem", { Styles: [this.item_style], Name: style.Name });
    }
    if ((reuseItem.isA("IfcPresentationStyleAssignment") && this.item_style.isA("IfcPresentationStyleAssignment"))) {
      this.file.remove(this.item_style);
      this.item_style = reuseItem;
    }
    reuseItem.Styles = [style];
    reuseItem.Name = style.Name;
    return reuseItem;
  }

}
