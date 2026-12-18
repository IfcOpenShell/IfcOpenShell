// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/add_resource_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";
import * as util_resource from "../../util/resource.js";

export function addResourceQuantity(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcQuantityCount", } = options;
  const resourceType = resource.isA();
  const supportedQuantities = util_resource.RESOURCES_TO_QUANTITIES[resourceType];
  if (!supportedQuantities.includes(ifcClass)) {
    throw new Error(`Resource type '${resourceType}' does not support quantity type '${ifcClass}'. Supported quantities: ${supportedQuantities.join(",")}`);
  }
  const quantity = file.create(ifcClass, { Name: "Unnamed" });
  if ((ifcClass === "IfcQuantityCount")) {
    quantity.set(3, 0);
  } else {
    quantity.set(3, 0.0);
  }
  const oldQuantity = resource.BaseQuantity;
  resource.BaseQuantity = quantity;
  if (oldQuantity) {
    util_element.removeDeep2(file, oldQuantity);
  }
  return quantity;
}
