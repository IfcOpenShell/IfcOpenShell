// Transpiled from src/ifcopenshell-python/ifcopenshell/api/spatial/assign_container.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_unassign_object from "../../api/aggregate/unassign_object.js";
import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";
import * as util_placement from "../../util/placement.js";

export function assignContainer(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, relatingStructure: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let previousContainersRels: any, product: any, productsWithContainers: any, productsWithoutContainers: any;
  if (!(products.length > 0)) {
    return null;
  }
  const productsSet = new Set<any>(products);
  let structureRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(relatingStructure.ContainsElements[Symbol.iterator]().next());
  previousContainersRels = new Set<any>();
  productsWithoutContainers = [];
  productsWithContainers = [];
  for (product of productsSet) {
    const productRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(product.ContainedInStructure[Symbol.iterator]().next());
    if ((productRel == null)) {
      productsWithoutContainers.push(product);
      continue;
    }
    if ((productRel !== structureRel)) {
      previousContainersRels.add(productRel);
      productsWithContainers.push(product);
    }
  }
  const productsToChange = [...productsWithoutContainers, ...productsWithContainers];
  if (!(productsToChange.length > 0)) {
    return structureRel;
  }
  api_aggregate_unassign_object.unassignObject(file, productsWithoutContainers);
  for (const rel of previousContainersRels) {
    const relatedElements = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedElements)].filter((v: any) => !other.has(v))))(new Set<any>(productsSet));
    if ((relatedElements?.size ?? 0) > 0) {
      rel.RelatedElements = Array.from<any>(relatedElements);
      api_owner_update_owner_history.updateOwnerHistory(file, rel);
    } else {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  if (structureRel) {
    structureRel.RelatedElements = Array.from<any>(new Set<any>([...new Set<any>(structureRel.RelatedElements), ...productsSet]));
    api_owner_update_owner_history.updateOwnerHistory(file, structureRel);
  } else {
    structureRel = file.create("IfcRelContainedInSpatialStructure", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedElements": Array.from<any>(productsSet), "RelatingStructure": relatingStructure }) });
  }
  for (product of productsToChange) {
    const placement = ("ObjectPlacement" in Object(product) ? product["ObjectPlacement"] : null);
    if ((placement && placement.isA("IfcLocalPlacement"))) {
      api_geometry_edit_object_placement.editObjectPlacement(file, product, { matrix: util_placement.getPlacement({ placement: product.ObjectPlacement }), isSi: false });
    }
  }
  return structureRel;
}
