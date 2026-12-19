// Transpiled from src/ifcopenshell-python/ifcopenshell/api/aggregate/assign_object.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { editObjectPlacement } from "../../api/geometry/edit_object_placement.js";
import { createOwnerHistory } from "../../api/owner/create_owner_history.js";
import { updateOwnerHistory } from "../../api/owner/update_owner_history.js";
import { unassignContainer } from "../../api/spatial/unassign_container.js";
import { removeDeep2 } from "../../util/element.js";
import { getPlacement } from "../../util/placement.js";

export function assignObject(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, relatingObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let previousAggregatesRels: any, product: any, productsWithAggregates: any, productsWithoutAggregates: any;
  if (!(products.length > 0)) {
    return null;
  }
  const productsSet = new Set<any>(products);
  let isDecomposedBy = (Array.from<any>(relatingObject.IsDecomposedBy).filter((i: any) => i.isA("IfcRelAggregates"))[0] ?? null);
  previousAggregatesRels = new Set<any>();
  productsWithoutAggregates = [];
  productsWithAggregates = [];
  for (product of productsSet) {
    const productRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(product.Decomposes[Symbol.iterator]().next());
    if ((productRel == null)) {
      productsWithoutAggregates.push(product);
      continue;
    }
    if ((productRel !== isDecomposedBy)) {
      previousAggregatesRels.add(productRel);
      productsWithAggregates.push(product);
    }
  }
  const productsToChange = [...productsWithoutAggregates, ...productsWithAggregates];
  if (!(productsToChange.length > 0)) {
    return isDecomposedBy;
  }
  const possiblyContainedProducts = productsWithoutAggregates.filter((p: any) => ("ContainedInStructure" in Object(p)));
  unassignContainer(file, possiblyContainedProducts);
  for (const decomposes of previousAggregatesRels) {
    const relatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(decomposes.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(productsSet));
    if ((relatedObjects?.size ?? 0) > 0) {
      decomposes.RelatedObjects = Array.from<any>(relatedObjects);
      updateOwnerHistory(file, decomposes);
    } else {
      const history = decomposes.OwnerHistory;
      file.remove(decomposes);
      if (history) {
        removeDeep2(file, history);
      }
    }
  }
  if (isDecomposedBy) {
    isDecomposedBy.RelatedObjects = Array.from<any>(new Set<any>([...new Set<any>(isDecomposedBy.RelatedObjects), ...productsSet]));
    updateOwnerHistory(file, isDecomposedBy);
  } else {
    isDecomposedBy = file.create("IfcRelAggregates", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": createOwnerHistory(file), "RelatedObjects": Array.from<any>(productsSet), "RelatingObject": relatingObject }) });
  }
  for (product of productsToChange) {
    const placement = ("ObjectPlacement" in Object(product) ? product["ObjectPlacement"] : null);
    if ((placement && placement.isA("IfcLocalPlacement"))) {
      editObjectPlacement(file, product, { matrix: getPlacement({ placement: product.ObjectPlacement }), isSi: false });
    }
  }
  return isDecomposedBy;
}
