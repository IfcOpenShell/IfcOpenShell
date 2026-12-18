// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/set_shape_aspect_constituents.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_material_add_constituent from "../../api/material/add_constituent.js";
import * as api_material_add_material_set from "../../api/material/add_material_set.js";
import * as api_material_assign_material from "../../api/material/assign_material.js";
import * as api_material_remove_material_set from "../../api/material/remove_material_set.js";
import * as api_material_unassign_material from "../../api/material/unassign_material.js";
import * as api_style_assign_item_style from "../../api/style/assign_item_style.js";
import * as util_element from "../../util/element.js";
import * as util_representation from "../../util/representation.js";

export function setShapeAspectConstituents(file: ifcopenshell.File, options: { element?: ifcopenshell.EntityInstance; context?: ifcopenshell.EntityInstance; materials?: { [key: string]: ifcopenshell.EntityInstance }; } = {}): void {
  let { element, context, materials, } = options;
  let aspect: any, material: any, name: any, names: any, style: any;
  let shouldCreateNewMaterialSet = false;
  if ((material = util_element.getMaterial(element))) {
    if ((material.isA("IfcMaterialConstituent") && ((names = material.MaterialConstituents.map((c: any) => (c.Name))).length === Object.keys(materials).length) && ((a: ReadonlySet<any>, b: ReadonlySet<any>) => a.size === b.size && [...a].every((v) => b.has(v)))(new Set<any>(names), new Set<any>(Object.keys(materials))))) {
      shouldCreateNewMaterialSet = false;
    } else {
      shouldCreateNewMaterialSet = true;
      api_material_unassign_material.unassignMaterial(file, [element]);
      if ((!(material.isA("IfcMaterial")) && !(file.getTotalInverses(material)))) {
        api_material_remove_material_set.removeMaterialSet(file, material);
      }
    }
  } else {
    shouldCreateNewMaterialSet = true;
  }
  if (shouldCreateNewMaterialSet) {
    const materialSet = api_material_add_material_set.addMaterialSet(file, { setType: "IfcMaterialConstituentSet" });
    for ([name, material] of Object.entries<any>(materials)) {
      api_material_add_constituent.addConstituent(file, materialSet, material, { name });
    }
    api_material_assign_material.assignMaterial(file, [element], { material: materialSet });
  }
  const styles = Object.fromEntries(Array.from<any>(Object.entries<any>(materials)).map(([n, m]: any) => [n, util_representation.getMaterialStyle(m, context)]));
  let representation = util_representation.getRepresentation(element, context);
  representation = util_representation.resolveRepresentation(representation);
  for (const item of representation.Items) {
    if ((aspect = util_representation.getItemShapeAspect(representation, item))) {
      if ((style = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(styles, aspect.Name))) {
        api_style_assign_item_style.assignItemStyle(file, item, style);
      }
    }
  }
}
