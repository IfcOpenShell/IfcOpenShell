// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_alignment_start_station.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_get_parent_alignment from "../../api/alignment/get_parent_alignment.js";
import * as util_element from "../../util/element.js";

export function getAlignmentStartStation(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): number {
  if (!(alignment.isA("IfcAlignment"))) {
    throw new Error(`Expected entity type to be IfcAlignment, instead received ${alignment.isA()}`);
  }
  let startStation = 0.0;
  const parentAlignment = api_alignment_get_parent_alignment.getParentAlignment(alignment);
  if (parentAlignment) {
    startStation = getAlignmentStartStation(file, parentAlignment);
  } else {
    const components = util_element.getComponents(alignment);
    for (const c of components) {
      if (c.isA("IfcReferent")) {
        startStation = util_element.getPset(c, "Pset_Stationing", { prop: "Station" });
        if (!((startStation == null))) {
          break;
        }
      }
    }
  }
  return startStation;
}
