// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/add_positioning_referent.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getCurve } from "../../api/alignment/get_curve.js";
import { updateFallbackPosition } from "../../api/alignment/update_fallback_position.js";
import { addPset } from "../../api/pset/add_pset.js";
import { editPset } from "../../api/pset/edit_pset.js";

export function addPositioningReferent(file: ifcopenshell.File, name: string, alignment: ifcopenshell.EntityInstance, distanceAlong: number, station: number, positionedProduct: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const curve = getCurve(alignment);
  let objectPlacement = null;
  const representation = null;
  if ((curve && curve.isA("IfcCompositeCurve") && (0 < curve.Segments.length))) {
    objectPlacement = file.create("IfcLinearPlacement", { RelativePlacement: file.create("IfcAxis2PlacementLinear", { Location: file.create("IfcPointByDistanceExpression", { DistanceAlong: file.create("IfcLengthMeasure", [distanceAlong]), OffsetLateral: null, OffsetVertical: null, OffsetLongitudinal: null, BasisCurve: curve }) }) });
    updateFallbackPosition(file, objectPlacement);
  } else {
    objectPlacement = file.create("IfcLocalPlacement", { PlacementRelTo: null, RelativePlacement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [alignment.ObjectPlacement.RelativePlacement.Location.Coordinates]) }) });
  }
  const referent = file.create("IfcReferent", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: null, Name: name, Description: null, ObjectType: null, ObjectPlacement: objectPlacement, Representation: representation, PredefinedType: "POSITION" });
  const psetStationing = addPset(file, referent, "Pset_Stationing");
  editPset(file, psetStationing, { properties: ({ "Station": station }) });
  if ((referent.Positions.length === 0)) {
    const relPositions = file.create("IfcRelPositions", { GlobalId: ifcopenshell.guid.new(), RelatingPositioningElement: referent, RelatedProducts: [positionedProduct] });
  } else {
    referent.Positions[0].RelatedProducts.push(...[positionedProduct]);
  }
  return referent;
}
