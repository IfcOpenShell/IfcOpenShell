// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_alignment_start_station.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { getParentAlignment } from "../../api/alignment/get_parent_alignment.js";
import { getComponents, getPset } from "../../util/element.js";

export function getAlignmentStartStation(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance): number {
  if (!(alignment.isA("IfcAlignment"))) {
    throw new Error(`Expected entity type to be IfcAlignment, instead received ${alignment.isA()}`);
  }
  let startStation = 0.0;
  const parentAlignment = getParentAlignment(alignment);
  if (parentAlignment) {
    startStation = getAlignmentStartStation(file, parentAlignment);
  } else {
    const components = getComponents(alignment);
    for (const c of components) {
      if (c.isA("IfcReferent")) {
        startStation = getPset(c, "Pset_Stationing", { prop: "Station" });
        if (!((startStation == null))) {
          break;
        }
      }
    }
  }
  return startStation;
}
