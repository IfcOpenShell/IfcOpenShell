// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/clip_solid.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_add_pset from "../../api/pset/add_pset.js";
import * as api_pset_edit_pset from "../../api/pset/edit_pset.js";
import * as util_data from "../../util/data.js";
import * as util_element from "../../util/element.js";
import * as util_unit from "../../util/unit.js";

export function clipSolid(file: ifcopenshell.File, item: ifcopenshell.EntityInstance, location: Array<number>, normal: Array<number>, options: { element?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { element = null, } = options;
  let data: any, pset: any;
  const unitScale = util_unit.calculateUnitScale(file);
  const clipping = new util_data.Clipping((Array.from<any>(location) as any), (Array.from<any>(normal) as any));
  const result = clipping.apply(file, item, unitScale);
  if ((element != null)) {
    const psetData = util_element.getPset(element, "BBIM_Boolean");
    if (Object.keys(psetData ?? {}).length > 0) {
      pset = file.byId(psetData["id"]);
      data = Array.from<any>(new Set<any>([...JSON.parse(psetData["Data"]), ...[result.id()]]));
    } else {
      pset = api_pset_add_pset.addPset(file, element, "BBIM_Boolean");
      data = [result.id()];
    }
    api_pset_edit_pset.editPset(file, pset, { properties: ({ "Data": JSON.stringify(data) }) });
  }
  return result;
}
