// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/remove_surface_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeSurfaceStyle(file: ifcopenshell.File, style: ifcopenshell.EntityInstance): void {
  let coords: any;
  const toDelete = new Set<any>();
  if (style.isA("IfcSurfaceStyleWithTextures")) {
    const textures = style.Textures;
    if ((file.schema() === "IFC2X3")) {
      textures.forEach((v: any) => toDelete.add(v));
    } else {
      for (const texture of textures) {
        if ((coords = texture.IsMappedBy).length > 0) {
          for (const coordinate of coords) {
            toDelete.add(coordinate);
          }
        } else {
          toDelete.add(texture);
        }
      }
    }
  }
  for (const attribute of style.entries().map(([, v]) => v)) {
    if (((attribute instanceof ifcopenshell.EntityInstance) && attribute.id())) {
      toDelete.add(attribute);
    }
  }
  file.remove(style);
  for (const element of toDelete) {
    util_element.removeDeep2(file, element);
  }
}
