// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/update_key_point_referents.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__get_key_point_tag from "../../api/alignment/_get_key_point_tag.js";
import * as api_alignment__get_segment_start_point_label from "../../api/alignment/_get_segment_start_point_label.js";
import * as api_alignment__sort_nest from "../../api/alignment/_sort_nest.js";
import * as api_alignment_get_alignment from "../../api/alignment/get_alignment.js";
import * as api_alignment_get_alignment_start_station from "../../api/alignment/get_alignment_start_station.js";
import * as api_alignment_get_layout_curve from "../../api/alignment/get_layout_curve.js";
import * as api_alignment_get_layout_segments from "../../api/alignment/get_layout_segments.js";
import * as api_alignment_has_zero_length_segment from "../../api/alignment/has_zero_length_segment.js";
import * as api_alignment_update_fallback_position from "../../api/alignment/update_fallback_position.js";
import * as api_pset_add_pset from "../../api/pset/add_pset.js";
import * as api_pset_edit_pset from "../../api/pset/edit_pset.js";
import * as api_pset_remove_pset from "../../api/pset/remove_pset.js";
import * as util_element from "../../util/element.js";

export function _removeReferent(file: ifcopenshell.File, referent: ifcopenshell.EntityInstance): void {
  for (const inverse of Array.from<any>(file.getInverse(referent))) {
    if (inverse.isA("IfcRelDefinesByProperties")) {
      api_pset_remove_pset.removePset(file, referent, inverse.RelatingPropertyDefinition);
    }
  }
  const objectPlacement = referent.ObjectPlacement;
  if ((objectPlacement && (file.getTotalInverses(objectPlacement) === 1))) {
    referent.ObjectPlacement = null;
    util_element.removeDeep2(file, objectPlacement);
  }
  file.remove(referent);
}

export function _createKeyPointReferent(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance, curve: ifcopenshell.EntityInstance | null, label: string, distanceAlong: number, station: number): ifcopenshell.EntityInstance {
  let objectPlacement: any;
  if ((curve && curve.isA("IfcCompositeCurve") && (0 < curve.Segments.length))) {
    objectPlacement = file.create("IfcLinearPlacement", { RelativePlacement: file.create("IfcAxis2PlacementLinear", { Location: file.create("IfcPointByDistanceExpression", { DistanceAlong: file.create("IfcLengthMeasure", [distanceAlong]), OffsetLateral: null, OffsetVertical: null, OffsetLongitudinal: null, BasisCurve: curve }) }) });
    api_alignment_update_fallback_position.updateFallbackPosition(file, objectPlacement);
  } else {
    objectPlacement = file.create("IfcLocalPlacement", { PlacementRelTo: null, RelativePlacement: file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [alignment.ObjectPlacement.RelativePlacement.Location.Coordinates]) }) });
  }
  const name = `${alignment.Name} ${api_alignment__get_key_point_tag._getKeyPointTag(file, label, station)}`;
  const referent = file.create("IfcReferent", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: null, Name: name, Description: null, ObjectType: null, ObjectPlacement: objectPlacement, Representation: null, PredefinedType: "POSITION" });
  const psetStationing = api_pset_add_pset.addPset(file, referent, "Pset_Stationing");
  api_pset_edit_pset.editPset(file, psetStationing, { properties: ({ "Station": station }) });
  return referent;
}

export function updateKeyPointReferents(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, options: { relNests?: any; clear?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { relNests = null, clear = false, } = options;
  let alignment: any, label: any, station: any;
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  const layoutAlignment = api_alignment_get_alignment.getAlignment(layout);
  if ((layoutAlignment == null)) {
    throw new Error(`${layout.isA()} #${layout.id()} is not nested under an IfcAlignment.`);
  }
  if ((relNests != null)) {
    if (!(relNests.RelatingObject.isA("IfcAlignment"))) {
      throw new Error(`Expected rel_nests.RelatingObject to be IfcAlignment, instead received ${relNests.RelatingObject.isA()}`);
    }
    alignment = relNests.RelatingObject;
  } else {
    alignment = layoutAlignment;
    relNests = file.create("IfcRelNests", { GlobalId: ifcopenshell.guid.new(), RelatingObject: alignment, RelatedObjects: [] });
  }
  if (clear) {
    for (const referent of Array.from<any>(relNests.RelatedObjects)) {
      _removeReferent(file, referent);
    }
    relNests.RelatedObjects = [];
  }
  let segments = Array.from<any>(api_alignment_get_layout_segments.getLayoutSegments(layout));
  if ((segments.length > 0 && api_alignment_has_zero_length_segment.hasZeroLengthSegment(layout))) {
    segments = segments.slice(0, (-1));
  }
  if (!(segments.length > 0)) {
    api_alignment__sort_nest._sortNest(relNests, ((x: any) => util_element.getPset(x, "Pset_Stationing", { prop: "Station" })));
    return relNests;
  }
  const startStation = api_alignment_get_alignment_start_station.getAlignmentStartStation(file, layoutAlignment);
  const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
  const isHorizontal = layout.isA("IfcAlignmentHorizontal");
  const newReferents = [];
  let distanceAlong = 0.0;
  let prevSegment = null;
  for (const segment of segments) {
    const dp = segment.DesignParameters;
    const segDistanceAlong = (isHorizontal ? distanceAlong : dp.StartDistAlong);
    label = api_alignment__get_segment_start_point_label._getSegmentStartPointLabel(prevSegment, segment);
    station = (startStation + segDistanceAlong);
    newReferents.push(_createKeyPointReferent(file, alignment, curve, label, segDistanceAlong, station));
    if (isHorizontal) {
      distanceAlong += dp.SegmentLength;
    } else {
      distanceAlong = (dp.StartDistAlong + dp.HorizontalLength);
    }
    prevSegment = segment;
  }
  label = api_alignment__get_segment_start_point_label._getSegmentStartPointLabel(prevSegment, null);
  station = (startStation + distanceAlong);
  newReferents.push(_createKeyPointReferent(file, alignment, curve, label, distanceAlong, station));
  relNests.RelatedObjects = [...(Array.from<any>(relNests.RelatedObjects) as any), ...(Array.from<any>(newReferents) as any)];
  api_alignment__sort_nest._sortNest(relNests, ((x: any) => util_element.getPset(x, "Pset_Stationing", { prop: "Station" })));
  return relNests;
}
