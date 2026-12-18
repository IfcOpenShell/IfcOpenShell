// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/add_stationing_referent.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { _referentDistanceAlong } from "../../api/alignment/_referent_distance_along.js";
import { _sortNest } from "../../api/alignment/_sort_nest.js";
import { getBasisCurve } from "../../api/alignment/get_basis_curve.js";
import { getCurve } from "../../api/alignment/get_curve.js";
import { getStationingNest } from "../../api/alignment/get_stationing_nest.js";
import { updateFallbackPosition } from "../../api/alignment/update_fallback_position.js";
import { addPset } from "../../api/pset/add_pset.js";
import { editPset } from "../../api/pset/edit_pset.js";

export function addStationingReferent(file: ifcopenshell.File, name: string, alignment: ifcopenshell.EntityInstance, distanceAlong: number, station: number, options: { incomingStation?: number | null; hasIncreasingStation?: boolean | null; onBasisCurve?: boolean | null; } = {}): ifcopenshell.EntityInstance {
  let { incomingStation = null, hasIncreasingStation = null, onBasisCurve = null, } = options;
  if ((onBasisCurve == null)) {
    onBasisCurve = true;
  }
  const curve = (onBasisCurve ? getBasisCurve(alignment) : getCurve(alignment));
  let objectPlacement = null;
  const representation = null;
  const onCurve = ((curve != null) && ((curve.isA("IfcCompositeCurve") && (0 < curve.Segments.length)) || curve.isA("IfcPolyline") || curve.isA("IfcIndexedPolyCurve")));
  if (onCurve) {
    objectPlacement = file.create("IfcLinearPlacement", { RelativePlacement: file.create("IfcAxis2PlacementLinear", { Location: file.create("IfcPointByDistanceExpression", { DistanceAlong: file.create("IfcLengthMeasure", [distanceAlong]), OffsetLateral: null, OffsetVertical: null, OffsetLongitudinal: null, BasisCurve: curve }) }) });
    updateFallbackPosition(file, objectPlacement);
  } else {
    objectPlacement = file.create("IfcLocalPlacement", { PlacementRelTo: null, RelativePlacement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", { Coordinates: [0.0, 0.0] }) }) });
  }
  const referent = file.create("IfcReferent", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: null, Name: name, Description: null, ObjectType: null, ObjectPlacement: objectPlacement, Representation: representation, PredefinedType: "STATION" });
  const properties: any = ({ "Station": station });
  if ((incomingStation != null)) {
    properties["IncomingStation"] = incomingStation;
  }
  if ((hasIncreasingStation != null)) {
    properties["HasIncreasingStation"] = hasIncreasingStation;
  }
  const psetStationing = addPset(file, referent, "Pset_Stationing");
  editPset(file, psetStationing, { properties });
  let nest = getStationingNest(file, alignment);
  if ((nest == null)) {
    nest = file.create("IfcRelNests", { GlobalId: ifcopenshell.guid.new(), RelatingObject: alignment, RelatedObjects: [referent] });
  } else {
    nest.RelatedObjects = [...(nest.RelatedObjects ?? []), ...[referent]];
  }
  _sortNest(nest, _referentDistanceAlong);
  return referent;
}
