// Transpiled from src/ifcopenshell-python/ifcopenshell/api/layer/add_layer_with_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type IfcLogical = boolean | "UNKNOWN";

export function addLayerWithStyle(file: ifcopenshell.File, options: { name?: string; on?: IfcLogical; frozen?: IfcLogical; blocked?: IfcLogical; styles?: Array<ifcopenshell.EntityInstance>; } = {}): ifcopenshell.EntityInstance {
  let { name = "Unnamed", on = "UNKNOWN", frozen = "UNKNOWN", blocked = "UNKNOWN", styles = [], } = options;
  return file.create("IfcPresentationLayerWithStyle", { Name: name, LayerOn: on, LayerFrozen: frozen, LayerBlocked: blocked, LayerStyles: styles });
}
