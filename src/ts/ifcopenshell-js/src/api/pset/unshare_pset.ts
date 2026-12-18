// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/unshare_pset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_pset_assign_pset from "../../api/pset/assign_pset.js";
import * as api_pset_unassign_pset from "../../api/pset/unassign_pset.js";
import * as util_element from "../../util/element.js";

export function unsharePset(file: ifcopenshell.File, products: Array<ifcopenshell.EntityInstance>, pset: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  let product: any, productsOccurrences: any, productsTypes: any, psetCopies: any;
  if (!(products.length > 0)) {
    throw new Error("No products provided.");
  }
  const psetElements = util_element.getElementsByPset(pset);
  const productsOriginal = products;
  if (((a: Set<any>, b: Set<any>) => a.size === b.size && [...a].every(v => b.has(v)))(new Set<any>(products), psetElements)) {
    products = products.slice(1);
  }
  if (!(products.length > 0)) {
    throw new Error(`Provided product is the only element to which pset is assigned: ${productsOriginal[0]}.`);
  }
  productsOccurrences = new Set<any>();
  productsTypes = new Set<any>();
  for (product of products) {
    if (product.isA("IfcTypeProduct")) {
      productsTypes.add(product);
    } else {
      productsOccurrences.add(product);
    }
  }
  api_pset_unassign_pset.unassignPset(file, products, pset);
  psetCopies = [];
  for (product of products) {
    const psetCopy = util_element.copy(file, pset);
    psetCopies.push(psetCopy);
    api_pset_assign_pset.assignPset(file, [product], psetCopy);
  }
  return psetCopies;
}
