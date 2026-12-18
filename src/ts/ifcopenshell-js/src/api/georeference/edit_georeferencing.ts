// Transpiled from src/ifcopenshell-python/ifcopenshell/api/georeference/edit_georeferencing.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_edit_pset from "../../api/pset/edit_pset.js";
import * as util_element from "../../util/element.js";

export function editGeoreferencing(file: ifcopenshell.File, options: { coordinateOperation?: { [key: string]: any } | null; projectedCrs?: { [key: string]: any } | null; } = {}): void {
  let { coordinateOperation = null, projectedCrs = null, } = options;
  let conversion: any, crs: any, k: any, name: any, projects: any, v: any, value: any;
  if ((file.schema() === "IFC2X3")) {
    if (!((projects = file.byType("IfcProject")).length > 0)) {
      return null;
    }
    const project = projects[0];
    if (Object.keys(projectedCrs ?? {}).length > 0) {
      if (Object.keys((crs = util_element.getPset(project, "ePSet_ProjectedCRS")) ?? {}).length > 0) {
        crs = file.byId(crs["id"]);
        for ([k, v] of Object.entries<any>(projectedCrs)) {
          if ((k === "Description")) {
            v = file.create("IfcText", [v]);
          } else if ((k === "Name")) {
            v = file.create("IfcLabel", [v]);
          } else if ((v != null)) {
            v = file.create("IfcIdentifier", [v]);
          }
        }
        api_pset_edit_pset.editPset(file, crs, { properties: projectedCrs });
      }
    }
    if (Object.keys(coordinateOperation ?? {}).length > 0) {
      if (Object.keys((conversion = util_element.getPset(project, "ePSet_MapConversion")) ?? {}).length > 0) {
        conversion = file.byId(conversion["id"]);
        for ([k, v] of Object.entries<any>(coordinateOperation)) {
          if (["XAxisAbscissa", "XAxisOrdinate", "Scale"].includes(k as any)) {
            v = file.create("IfcReal", [v]);
          } else {
            v = file.create("IfcLengthMeasure", [v]);
          }
        }
        api_pset_edit_pset.editPset(file, conversion, { properties: coordinateOperation });
      }
    }
    return null;
  }
  if (Object.keys(projectedCrs ?? {}).length > 0) {
    crs = file.byType("IfcProjectedCRS")[0];
    for ([name, value] of Object.entries<any>(projectedCrs)) {
      (crs[name] = value);
    }
  }
  if (Object.keys(coordinateOperation ?? {}).length > 0) {
    conversion = file.byType("IfcCoordinateOperation")[0];
    for ([name, value] of Object.entries<any>(coordinateOperation)) {
      (conversion[name] = value);
    }
  }
}
