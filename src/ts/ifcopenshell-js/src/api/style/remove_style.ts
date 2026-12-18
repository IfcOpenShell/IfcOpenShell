// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/remove_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_style_remove_surface_style from "../../api/style/remove_surface_style.js";
import * as util_element from "../../util/element.js";

export function removeStyle(file: ifcopenshell.File, style: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(style); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(style: ifcopenshell.EntityInstance, options: { doNotDelete?: Iterable<ifcopenshell.EntityInstance>; } = {}): void {
    let { doNotDelete = [], } = options;
    let style_: any;
    this.purgeInverses(style);
    const ifcClass = style.isA();
    if ((ifcClass === "IfcSurfaceStyle")) {
      for (style_ of style.Styles) {
        api_style_remove_surface_style.removeSurfaceStyle(this.file, style_);
      }
    } else if ((ifcClass === "IfcFillAreaStyle")) {
      for (style_ of style.FillStyles) {
        util_element.removeDeep2(this.file, style_, { alsoConsider: [style], doNotDelete: Array.from<any>(doNotDelete) });
      }
    }
    this.file.remove(style);
  }

  purgeInverses(style: ifcopenshell.EntityInstance): void {
    for (const inverse of this.file.getInverse(style)) {
      if (inverse.isA("IfcStyledItem")) {
        if ((inverse.Styles.length === 1)) {
          this.purgeStyledRepresentations(inverse);
          this.file.remove(inverse);
        }
      } else if (inverse.isA("IfcFillAreaStyleHatching")) {
        this.purgeFillAreaStyleHatching(inverse, style);
      }
    }
  }

  purgeStyledRepresentations(styledItem: ifcopenshell.EntityInstance): void {
    for (const inverse of this.file.getInverse(styledItem)) {
      if ((inverse.isA("IfcStyledRepresentation") && (inverse.Items.length === 1))) {
        this.purgeMaterialDefinitionRepresentations(inverse);
        this.file.remove(inverse);
      }
    }
  }

  purgeMaterialDefinitionRepresentations(styledRepresentation: ifcopenshell.EntityInstance): void {
    for (const inverse of this.file.getInverse(styledRepresentation)) {
      if ((inverse.isA("IfcMaterialDefinitionRepresentation") && (inverse.Representations.length === 1))) {
        this.file.remove(inverse);
      }
    }
  }

  purgeFillAreaStyleHatching(fillAreaStyleHatching: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance): void {
    for (const inverse of this.file.getInverse(fillAreaStyleHatching)) {
      if (inverse.isA("IfcFillAreaStyle")) {
        this.execute(inverse, { doNotDelete: [fillAreaStyleHatching, style] });
      }
    }
    util_element.removeDeep2(this.file, fillAreaStyleHatching, { doNotDelete: [style] });
  }

}
