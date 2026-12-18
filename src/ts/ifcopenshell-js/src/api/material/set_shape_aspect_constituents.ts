// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/set_shape_aspect_constituents.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addConstituent } from "../../api/material/add_constituent.js";
import { addMaterialSet } from "../../api/material/add_material_set.js";
import { assignMaterial } from "../../api/material/assign_material.js";
import { removeMaterialSet } from "../../api/material/remove_material_set.js";
import { unassignMaterial } from "../../api/material/unassign_material.js";
import { assignItemStyle } from "../../api/style/assign_item_style.js";
import { getMaterial } from "../../util/element.js";
import { getItemShapeAspect, getMaterialStyle, getRepresentation, resolveRepresentation } from "../../util/representation.js";

export function setShapeAspectConstituents(file: ifcopenshell.File, options: { element?: ifcopenshell.EntityInstance; context?: ifcopenshell.EntityInstance; materials?: { [key: string]: ifcopenshell.EntityInstance }; } = {}): void {
  let { element, context, materials, } = options;
  let aspect: any, material: any, name: any, names: any, style: any;
  let shouldCreateNewMaterialSet = false;
  if ((material = getMaterial(element))) {
    if ((material.isA("IfcMaterialConstituent") && ((names = material.MaterialConstituents.map((c: any) => (c.Name))).length === Object.keys(materials).length) && ((a: ReadonlySet<any>, b: ReadonlySet<any>) => a.size === b.size && [...a].every((v) => b.has(v)))(new Set<any>(names), new Set<any>(Object.keys(materials))))) {
      shouldCreateNewMaterialSet = false;
    } else {
      shouldCreateNewMaterialSet = true;
      unassignMaterial(file, [element]);
      if ((!(material.isA("IfcMaterial")) && !(file.getTotalInverses(material)))) {
        removeMaterialSet(file, material);
      }
    }
  } else {
    shouldCreateNewMaterialSet = true;
  }
  if (shouldCreateNewMaterialSet) {
    const materialSet = addMaterialSet(file, { setType: "IfcMaterialConstituentSet" });
    for ([name, material] of Object.entries<any>(materials)) {
      addConstituent(file, materialSet, material, { name });
    }
    assignMaterial(file, [element], { material: materialSet });
  }
  const styles = Object.fromEntries(Array.from<any>(Object.entries<any>(materials)).map(([n, m]: any) => [n, getMaterialStyle(m, context)]));
  let representation = getRepresentation(element, context);
  representation = resolveRepresentation(representation);
  for (const item of representation.Items) {
    if ((aspect = getItemShapeAspect(representation, item))) {
      if ((style = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(styles, aspect.Name))) {
        assignItemStyle(file, item, style);
      }
    }
  }
}
