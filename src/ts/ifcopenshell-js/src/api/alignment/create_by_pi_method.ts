// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_by_pi_method.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_add_stationing_referent from "../../api/alignment/add_stationing_referent.js";
import * as api_alignment_create from "../../api/alignment/create.js";
import * as api_alignment_get_horizontal_layout from "../../api/alignment/get_horizontal_layout.js";
import * as api_alignment_get_vertical_layout from "../../api/alignment/get_vertical_layout.js";
import * as api_alignment_layout_horizontal_alignment_by_pi_method from "../../api/alignment/layout_horizontal_alignment_by_pi_method.js";
import * as api_alignment_layout_vertical_alignment_by_pi_method from "../../api/alignment/layout_vertical_alignment_by_pi_method.js";
import * as util_alignment from "../../util/alignment.js";

export function createByPiMethod(file: ifcopenshell.File, name: string, hpoints: Array<Array<number>>, radii: Array<number>, options: { vpoints?: Array<Array<number>>; lengths?: Array<number>; startStation?: number | null; } = {}): ifcopenshell.EntityInstance {
  let { vpoints = null, lengths = null, startStation = null, } = options;
  const includeVertical = ((!(vpoints?.length > 0) ? vpoints : lengths)?.length > 0 ? true : false);
  const alignment = api_alignment_create.create(file, name, { includeVertical });
  const horizontalLayout = api_alignment_get_horizontal_layout.getHorizontalLayout(alignment);
  api_alignment_layout_horizontal_alignment_by_pi_method.layoutHorizontalAlignmentByPiMethod(file, horizontalLayout, hpoints, radii);
  if (includeVertical) {
    const verticalLayout = api_alignment_get_vertical_layout.getVerticalLayout(alignment);
    api_alignment_layout_vertical_alignment_by_pi_method.layoutVerticalAlignmentByPiMethod(file, verticalLayout, vpoints, lengths);
  }
  if ((startStation != null)) {
    const referentName = `${name} ${util_alignment.stationAsString(file, startStation)}`;
    api_alignment_add_stationing_referent.addStationingReferent(file, referentName, alignment, 0.0, startStation);
  }
  return alignment;
}
