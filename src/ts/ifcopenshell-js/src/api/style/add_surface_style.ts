// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/add_surface_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_style_edit_surface_style from "../../api/style/edit_surface_style.js";
import * as api_style_remove_surface_style from "../../api/style/remove_surface_style.js";

export type SURFACE_STYLE_TYPES = "IfcSurfaceStyleShading" | "IfcSurfaceStyleRendering" | "IfcSurfaceStyleWithTextures" | "IfcSurfaceStyleLighting" | "IfcSurfaceStyleRefraction" | "IfcExternallyDefinedSurfaceStyle";

export function addSurfaceStyle(file: ifcopenshell.File, style: ifcopenshell.EntityInstance, options: { ifcClass?: string; attributes?: { [key: string]: any } | null; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcSurfaceStyleShading", attributes = null, } = options;
  let styles: any;
  attributes = ((Object.keys(attributes ?? {}).length > 0) ? attributes : ({  }));
  const styleItem = file.create(ifcClass);
  api_style_edit_surface_style.editSurfaceStyle(file, styleItem, attributes);
  styles = Array.from<any>((style.Styles ?? []));
  let selectClass = ifcClass;
  if ((selectClass === "IfcSurfaceStyleRendering")) {
    selectClass = "IfcSurfaceStyleShading";
  }
  const duplicateItems = styles.filter((s: any) => s.isA(selectClass));
  for (const duplicateItem of duplicateItems) {
    api_style_remove_surface_style.removeSurfaceStyle(file, duplicateItem);
  }
  styles = Array.from<any>((style.Styles ?? []));
  styles.push(styleItem);
  style.Styles = styles;
  return styleItem;
}
