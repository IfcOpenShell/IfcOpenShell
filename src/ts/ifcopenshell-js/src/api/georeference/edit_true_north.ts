// Transpiled from src/ifcopenshell-python/ifcopenshell/api/georeference/edit_true_north.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";
import * as util_geolocation from "../../util/geolocation.js";

export function editTrueNorth(file: ifcopenshell.File, options: { trueNorth?: any; } = {}): void {
  let { trueNorth = 0.0, } = options;
  let x: any, y: any;
  [x, y] = [null, null];
  if ((typeof trueNorth === "number" || (typeof trueNorth === "number" && Number.isInteger(trueNorth)))) {
    [x, y] = util_geolocation.angle2yaxis(trueNorth);
  } else if ((trueNorth != null)) {
    [x, y] = trueNorth;
  }
  for (const context of file.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
    if ((context.TrueNorth && (trueNorth == null))) {
      const oldTrueNorth = context.TrueNorth;
      context.TrueNorth = null;
      if (!(file.getTotalInverses(oldTrueNorth))) {
        util_element.removeDeep2(file, oldTrueNorth);
      }
      continue;
    }
    if ((trueNorth == null)) {
      continue;
    }
    if (context.TrueNorth) {
      if ((file.getTotalInverses(context.TrueNorth) !== 1)) {
        context.TrueNorth = file.create("IfcDirection");
      }
    } else {
      context.TrueNorth = file.create("IfcDirection");
    }
    if (!(((x != null) && (y != null)))) throw new Error("AssertionError: x is not None and y is not None");
    context.TrueNorth.DirectionRatios = [x, y];
  }
}
