// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_get_key_point_tag.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_alignment from "../../util/alignment.js";

export function _getKeyPointTag(file: ifcopenshell.File, label: string, station: number): string {
  return `${util_alignment.stationAsString(file, station)} (${label})`;
}
