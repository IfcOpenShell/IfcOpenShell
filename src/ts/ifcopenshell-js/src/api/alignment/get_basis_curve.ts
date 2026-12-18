// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_basis_curve.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_representation from "../../util/representation.js";

export function getBasisCurve(alignment: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let axis = null;
  const representations = util_representation.getRepresentationsIter(alignment);
  for (const representation of representations) {
    if ((((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve2D")) || ((representation.RepresentationIdentifier === "FootPrint") && (representation.RepresentationType === "Curve2D")) || ((representation.RepresentationIdentifier === "Axis") && (representation.RepresentationType === "Curve3D")))) {
      axis = representation;
      return (((axis.Items == null) || (axis.Items.length === 0)) ? null : axis.Items[0]);
    }
  }
  if (((axis == null) && (0 < alignment.Decomposes.length))) {
    const parentAlignment = alignment.Decomposes[0].RelatingObject;
    return getBasisCurve(parentAlignment);
  }
  return null;
}
