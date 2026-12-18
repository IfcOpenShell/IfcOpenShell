// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/add_layer.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_unit from "../../util/unit.js";

export function addLayer(file: ifcopenshell.File, layerSet: ifcopenshell.EntityInstance, material: ifcopenshell.EntityInstance, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, } = options;
  let layer: any;
  const unitScale = util_unit.calculateUnitScale(file);
  const layers = Array.from<any>((layerSet.MaterialLayers ?? []));
  if ((file.schema() === "IFC2X3")) {
    layer = file.create("IfcMaterialLayer", { Material: material, LayerThickness: (0.1 / unitScale) });
  } else {
    layer = file.create("IfcMaterialLayer", { Material: material, LayerThickness: (0.1 / unitScale), Name: name });
  }
  layers.push(layer);
  layerSet.MaterialLayers = layers;
  return layer;
}
