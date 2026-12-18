// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_representation from "../../util/representation.js";

export function getCurve(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let axis = null;
  const representations = util_representation.getRepresentationsIter(alignment);
  for (const representation of representations) {
    if (((representation.RepresentationIdentifier === "Axis") && ((representation.RepresentationType === "Curve2D") || (representation.RepresentationType === "Curve3D")))) {
      axis = representation;
      break;
    }
  }
  return (((axis == null) || (axis.Items.length === 0)) ? null : axis.Items[0]);
}
