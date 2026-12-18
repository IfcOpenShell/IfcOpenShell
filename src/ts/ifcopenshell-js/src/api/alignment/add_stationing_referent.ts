// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/add_stationing_referent.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__referent_distance_along from "../../api/alignment/_referent_distance_along.js";
import * as api_alignment__sort_nest from "../../api/alignment/_sort_nest.js";
import * as api_alignment_get_basis_curve from "../../api/alignment/get_basis_curve.js";
import * as api_alignment_get_curve from "../../api/alignment/get_curve.js";
import * as api_alignment_get_stationing_nest from "../../api/alignment/get_stationing_nest.js";
import * as api_alignment_update_fallback_position from "../../api/alignment/update_fallback_position.js";
import * as api_pset_add_pset from "../../api/pset/add_pset.js";
import * as api_pset_edit_pset from "../../api/pset/edit_pset.js";

export function addStationingReferent(file: ifcopenshell.File, name: string, alignment: ifcopenshell.EntityInstance, distanceAlong: number, station: number, options: { incomingStation?: number | null; hasIncreasingStation?: boolean | null; onBasisCurve?: boolean | null; } = {}): ifcopenshell.EntityInstance {
  let { incomingStation = null, hasIncreasingStation = null, onBasisCurve = null, } = options;
  if ((onBasisCurve == null)) {
    onBasisCurve = true;
  }
  const curve = (onBasisCurve ? api_alignment_get_basis_curve.getBasisCurve(alignment) : api_alignment_get_curve.getCurve(alignment));
  let objectPlacement = null;
  const representation = null;
  const onCurve = ((curve != null) && ((curve.isA("IfcCompositeCurve") && (0 < curve.Segments.length)) || curve.isA("IfcPolyline") || curve.isA("IfcIndexedPolyCurve")));
  if (onCurve) {
    objectPlacement = file.create("IfcLinearPlacement", { RelativePlacement: file.create("IfcAxis2PlacementLinear", { Location: file.create("IfcPointByDistanceExpression", { DistanceAlong: file.create("IfcLengthMeasure", [distanceAlong]), OffsetLateral: null, OffsetVertical: null, OffsetLongitudinal: null, BasisCurve: curve }) }) });
    api_alignment_update_fallback_position.updateFallbackPosition(file, objectPlacement);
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
  const psetStationing = api_pset_add_pset.addPset(file, referent, "Pset_Stationing");
  api_pset_edit_pset.editPset(file, psetStationing, { properties });
  let nest = api_alignment_get_stationing_nest.getStationingNest(file, alignment);
  if ((nest == null)) {
    nest = file.create("IfcRelNests", { GlobalId: ifcopenshell.guid.new(), RelatingObject: alignment, RelatedObjects: [referent] });
  } else {
    nest.RelatedObjects = [...(nest.RelatedObjects ?? []), ...[referent]];
  }
  api_alignment__sort_nest._sortNest(nest, api_alignment__referent_distance_along._referentDistanceAlong);
  return referent;
}
