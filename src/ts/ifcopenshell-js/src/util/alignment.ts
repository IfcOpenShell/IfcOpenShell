// Transpiled from src/ifcopenshell-python/ifcopenshell/util/alignment.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as api_alignment_add_zero_length_segment from "../api/alignment/add_zero_length_segment.js";
import * as api_alignment_create_representation from "../api/alignment/create_representation.js";
import * as api_alignment_get_alignment_layouts from "../api/alignment/get_alignment_layouts.js";
import * as api_alignment_get_layout_curve from "../api/alignment/get_layout_curve.js";
import * as api_alignment_update_fallback_position from "../api/alignment/update_fallback_position.js";
import * as util_unit from "../util/unit.js";

export function addLinearPlacementFallbackPosition(file: ifcopenshell.File): ifcopenshell.File {
  const patchedFile = ifcopenshell.File.fromString(file.toString());
  const linearPlacements = patchedFile.byType("IfcLinearPlacement");
  for (const lp of linearPlacements) {
    api_alignment_update_fallback_position.updateFallbackPosition(patchedFile, lp);
  }
  return patchedFile;
}

export function createAlignmentGeometry(file: ifcopenshell.File): ifcopenshell.File {
  const patchedFile = ifcopenshell.File.fromString(file.toString());
  const alignments = patchedFile.byType("IfcAlignment");
  for (const alignment of alignments) {
    api_alignment_create_representation.createRepresentation(patchedFile, alignment);
  }
  return patchedFile;
}

export function appendZeroLengthSegments(file: ifcopenshell.File): ifcopenshell.File {
  const patchedFile = ifcopenshell.File.fromString(file.toString());
  const alignments = patchedFile.byType("IfcAlignment");
  for (const alignment of alignments) {
    const layouts = api_alignment_get_alignment_layouts.getAlignmentLayouts(alignment);
    for (const layout of layouts) {
      api_alignment_add_zero_length_segment.addZeroLengthSegment(patchedFile, layout);
      const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
      if (curve) {
        api_alignment_add_zero_length_segment.addZeroLengthSegment(patchedFile, curve);
      }
    }
  }
  return patchedFile;
}

export function stationAsString(file: ifcopenshell.File, sta: number): any {
  let plusSeperator: any, precision: any, station: any;
  const unitType = util_unit.getProjectUnit(file, "LENGTHUNIT");
  const projectUnitToMetres = util_unit.calculateUnitScale(file);
  if (unitType.isA("IfcConversionBasedUnit")) {
    station = ((sta * projectUnitToMetres) / 0.3048);
    plusSeperator = 2;
    precision = 2;
  } else {
    station = (sta * projectUnitToMetres);
    plusSeperator = 3;
    precision = 3;
  }
  const value = Math.abs(station);
  const shifter = Math.pow(10.0, plusSeperator);
  let v1 = Math.floor((value / shifter));
  let v2 = (value - (v1 * shifter));
  if (((a: number, b: number, o: { relTol?: number; absTol?: number } = {}) => Math.abs(a - b) <= Math.max((o.relTol ?? 1e-9) * Math.max(Math.abs(a), Math.abs(b)), o.absTol ?? 0))((v2 - shifter), 0.0, { absTol: (5.0 * Math.pow(10.0, (-(precision + 1)))) })) {
    v2 = 0.0;
    v1 += 1;
  }
  v1 = ((station < 0) ? ((-1) * v1) : v1);
  let stationString = `${String(v1)}+${((v: number) => (v < 0 ? "-" : "") + Math.abs(v).toFixed(precision).padStart(((plusSeperator + precision) + 1) - (v < 0 ? 1 : 0), "0"))(v2)}`;
  if (((v1 === 0) && (station < 0))) {
    stationString = ("-" + stationString);
  }
  return stationString;
}
