// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { _addSegmentToCurve } from "../../api/alignment/_add_segment_to_curve.js";
import { _createGeometricRepresentation } from "../../api/alignment/_create_geometric_representation.js";
import { getAlignmentLayouts } from "../../api/alignment/get_alignment_layouts.js";
import { getAlignmentSegmentNest } from "../../api/alignment/get_alignment_segment_nest.js";
import { getBasisCurve } from "../../api/alignment/get_basis_curve.js";
import { getLayoutCurve } from "../../api/alignment/get_layout_curve.js";
import { getStationingNest } from "../../api/alignment/get_stationing_nest.js";
import { updateFallbackPosition } from "../../api/alignment/update_fallback_position.js";

export function createRepresentation(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): void {
  const expectedType = "IfcAlignment";
  if (!(alignment.isA(expectedType))) {
    throw new Error(`Expected to see type '${expectedType}', instead received '${alignment.isA()}'.`);
  }
  if (alignment.Representation) {
    return null;
  }
  _createGeometricRepresentation(file, alignment);
  const layouts = getAlignmentLayouts(alignment);
  for (const layout of layouts) {
    const curve = getLayoutCurve(layout);
    const layoutNest = getAlignmentSegmentNest(layout);
    for (const segment of layoutNest.RelatedObjects) {
      _addSegmentToCurve(file, segment, curve);
    }
  }
  const stationingNest = getStationingNest(file, alignment);
  if ((stationingNest && (0 < stationingNest.RelatedObjects.length) && stationingNest.RelatedObjects[0].ObjectPlacement && !(stationingNest.RelatedObjects[0].ObjectPlacement.isA("IfcLinearPlacement")))) {
    const basisCurve = getBasisCurve(alignment);
    if (stationingNest.RelatedObjects[0].ObjectPlacement) {
      if (stationingNest.RelatedObjects[0].ObjectPlacement.RelativePlacement.Location) {
        file.remove(stationingNest.RelatedObjects[0].ObjectPlacement.RelativePlacement.Location);
      }
      if (stationingNest.RelatedObjects[0].ObjectPlacement.RelativePlacement.RefDirection) {
        file.remove(stationingNest.RelatedObjects[0].ObjectPlacement.RelativePlacement.RefDirection);
      }
      file.remove(stationingNest.RelatedObjects[0].ObjectPlacement.RelativePlacement);
      file.remove(stationingNest.RelatedObjects[0].ObjectPlacement);
    }
    const lp = file.create("IfcLinearPlacement", { RelativePlacement: file.create("IfcAxis2PlacementLinear", { Location: file.create("IfcPointByDistanceExpression", { DistanceAlong: file.create("IfcLengthMeasure", [0.0]), OffsetLateral: null, OffsetVertical: null, OffsetLongitudinal: null, BasisCurve: basisCurve }) }) });
    updateFallbackPosition(file, lp);
    stationingNest.RelatedObjects[0].ObjectPlacement = lp;
  }
}
