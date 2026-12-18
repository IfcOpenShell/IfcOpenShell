// Transpiled from src/ifcopenshell-python/ifcopenshell/api/georeference/remove_georeferencing.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_remove_pset from "../../api/pset/remove_pset.js";
import * as util_element from "../../util/element.js";

export function removeGeoreferencing(file: ifcopenshell.File): void {
  let pset: any, unit: any;
  if ((file.schema() === "IFC2X3")) {
    const project = file.byType("IfcProject")[0];
    if (Object.keys((pset = util_element.getPset(project, "ePSet_ProjectedCRS")) ?? {}).length > 0) {
      api_pset_remove_pset.removePset(file, project, file.byId(pset["id"]));
    }
    if (Object.keys((pset = util_element.getPset(project, "ePSet_MapConversion")) ?? {}).length > 0) {
      api_pset_remove_pset.removePset(file, project, file.byId(pset["id"]));
    }
    return null;
  }
  for (const projectedCrs of file.byType("IfcProjectedCRS")) {
    if (((unit = projectedCrs.MapUnit) && (file.getTotalInverses(unit) === 1))) {
      projectedCrs.MapUnit = null;
      util_element.removeDeep2(file, unit);
    }
    file.remove(projectedCrs);
  }
  for (const coordinateOperation of file.byType("IfcCoordinateOperation")) {
    file.remove(coordinateOperation);
  }
}
