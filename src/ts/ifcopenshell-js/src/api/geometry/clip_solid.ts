// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/clip_solid.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addPset } from "../../api/pset/add_pset.js";
import { editPset } from "../../api/pset/edit_pset.js";
import { Clipping } from "../../util/data.js";
import { getPset } from "../../util/element.js";
import { calculateUnitScale } from "../../util/unit.js";

export function clipSolid(file: ifcopenshell.File, item: ifcopenshell.EntityInstance, location: Array<number>, normal: Array<number>, options: { element?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { element = null, } = options;
  let data: any, pset: any;
  const unitScale = calculateUnitScale(file);
  const clipping = new Clipping((Array.from<any>(location) as any), (Array.from<any>(normal) as any));
  const result = clipping.apply(file, item, unitScale);
  if ((element != null)) {
    const psetData = getPset(element, "BBIM_Boolean");
    if (Object.keys(psetData ?? {}).length > 0) {
      pset = file.byId(psetData["id"]);
      data = Array.from<any>(new Set<any>([...JSON.parse(psetData["Data"]), ...[result.id()]]));
    } else {
      pset = addPset(file, element, "BBIM_Boolean");
      data = [result.id()];
    }
    editPset(file, pset, { properties: ({ "Data": JSON.stringify(data) }) });
  }
  return result;
}
