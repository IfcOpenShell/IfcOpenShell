// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_referent_distance_along.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function _referentDistanceAlong(referent: ifcopenshell.EntityInstance): number {
  const placement = referent.ObjectPlacement;
  if ((placement && placement.isA("IfcLinearPlacement"))) {
    return placement.RelativePlacement.Location.DistanceAlong.wrappedValue;
  }
  return 0.0;
}
