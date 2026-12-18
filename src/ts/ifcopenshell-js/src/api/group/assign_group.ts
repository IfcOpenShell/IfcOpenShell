// Transpiled from src/ifcopenshell-python/ifcopenshell/api/group/assign_group.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";

export function assignGroup(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, group: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let isGroupedBy: any;
  if (!(products.length > 0)) {
    return null;
  }
  if (!((isGroupedBy = group.IsGroupedBy).length > 0)) {
    return file.create("IfcRelAssignsToGroup", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedObjects": products, "RelatingGroup": group }) });
  }
  const rel = isGroupedBy[0];
  const relatedObjects = ((t: any) => ((t?.size ?? 0) > 0) ? t : new Set<any>())(new Set<any>(rel.RelatedObjects));
  const productsSet = new Set<any>(products);
  if (productsSet.isSubsetOf(relatedObjects)) {
    return rel;
  }
  rel.RelatedObjects = Array.from<any>(new Set<any>([...relatedObjects, ...productsSet]));
  api_owner_update_owner_history.updateOwnerHistory(file, rel);
  return rel;
}
