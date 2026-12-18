// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/remove_pset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removePset(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, pset: ifcopenshell.EntityInstance): void {
  let history: any;
  const toPurge = [];
  let shouldRemovePset = true;
  for (const inverse of file.getInverse(pset)) {
    if (inverse.isA("IfcRelDefinesByProperties")) {
      if ((!(inverse.RelatedObjects.length > 0) || (inverse.RelatedObjects.length === 1))) {
        toPurge.push(inverse);
      } else {
        const relatedObjects = Array.from<any>(inverse.RelatedObjects);
        ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(product));
        inverse.RelatedObjects = relatedObjects;
        shouldRemovePset = false;
      }
    }
  }
  if (shouldRemovePset) {
    let properties = [];
    if (pset.isA("IfcPropertySet")) {
      properties = (pset.HasProperties ?? []);
    } else if (pset.isA("IfcQuantitySet")) {
      properties = (pset.Quantities ?? []);
    } else if (["IfcMaterialProperties", "IfcProfileProperties"].includes(pset.isA())) {
      properties = (pset.Properties ?? []);
    }
    for (const prop of properties) {
      if ((file.getTotalInverses(prop) !== 1)) {
        continue;
      }
      if (prop.isA("IfcPropertyEnumeratedValue")) {
        const enumeration = prop.EnumerationReference;
        if ((enumeration && (file.getTotalInverses(enumeration) === 1))) {
          file.remove(enumeration);
        }
      }
      file.remove(prop);
    }
    history = ("OwnerHistory" in Object(pset) ? pset["OwnerHistory"] : null);
    file.remove(pset);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  for (const element of toPurge) {
    history = ("OwnerHistory" in Object(element) ? element["OwnerHistory"] : null);
    file.remove(element);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
}
