// Transpiled from src/ifcopenshell-python/ifcopenshell/api/grid/create_grid_axis.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function createGridAxis(file: ifcopenshell.File, grid: ifcopenshell.EntityInstance, options: { axisTag?: string; sameSense?: boolean; uvwAxes?: string; } = {}): ifcopenshell.EntityInstance {
  let { axisTag = "A", sameSense = true, uvwAxes = "UAxes", } = options;
  const element = file.create("IfcGridAxis", { ...({ "AxisTag": axisTag, "SameSense": sameSense }) });
  const axes = Array.from<any>((grid[uvwAxes] ?? []));
  axes.push(element);
  (grid[uvwAxes] = axes);
  return element;
}
