// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_by_pi_method.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addStationingReferent } from "../../api/alignment/add_stationing_referent.js";
import { create } from "../../api/alignment/create.js";
import { getHorizontalLayout } from "../../api/alignment/get_horizontal_layout.js";
import { getVerticalLayout } from "../../api/alignment/get_vertical_layout.js";
import { layoutHorizontalAlignmentByPiMethod } from "../../api/alignment/layout_horizontal_alignment_by_pi_method.js";
import { layoutVerticalAlignmentByPiMethod } from "../../api/alignment/layout_vertical_alignment_by_pi_method.js";
import { stationAsString } from "../../util/alignment.js";

export function createByPiMethod(file: ifcopenshell.File, name: string, hpoints: Array<Array<number>>, radii: Array<number>, options: { vpoints?: Array<Array<number>>; lengths?: Array<number>; startStation?: number | null; } = {}): ifcopenshell.EntityInstance {
  let { vpoints = null, lengths = null, startStation = null, } = options;
  const includeVertical = ((!(vpoints?.length > 0) ? vpoints : lengths)?.length > 0 ? true : false);
  const alignment = create(file, name, { includeVertical });
  const horizontalLayout = getHorizontalLayout(alignment);
  layoutHorizontalAlignmentByPiMethod(file, horizontalLayout, hpoints, radii);
  if (includeVertical) {
    const verticalLayout = getVerticalLayout(alignment);
    layoutVerticalAlignmentByPiMethod(file, verticalLayout, vpoints, lengths);
  }
  if ((startStation != null)) {
    const referentName = `${name} ${stationAsString(file, startStation)}`;
    addStationingReferent(file, referentName, alignment, 0.0, startStation);
  }
  return alignment;
}
