// Transpiled from src/ifcopenshell-python/ifcopenshell/api/group/update_group_products.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as util_element from "../../util/element.js";

export function updateGroupProducts(file: ifcopenshell.File, group: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>): ifcopenshell.EntityInstance {
  let rel: any;
  if (!(group.IsGroupedBy.length > 0)) {
    return file.create("IfcRelAssignsToGroup", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": products, "RelatingGroup": group }) });
  } else {
    const rels = group.IsGroupedBy;
    const objects = new Set<any>(products);
    for (rel of rels) {
      rel.RelatedObjects.filter((g: any) => g.isA("IfcGroup")).forEach((v: any) => objects.add(v));
    }
    const toPurge = rels.slice(1);
    for (rel of toPurge) {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
    rels[0].RelatedObjects = Array.from<any>(objects);
    return rels[0];
  }
  return null;
}
