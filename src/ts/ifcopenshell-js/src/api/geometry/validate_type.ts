// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/validate_type.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_add_boolean from "../../api/geometry/add_boolean.js";
import * as util_representation from "../../util/representation.js";

export function validateType(file: ifcopenshell.File, representation: ifcopenshell.EntityInstance, options: { preferredItem?: any; } = {}): boolean {
  let { preferredItem = null, } = options;
  let i: any, item: any;
  function isOperand(item: ifcopenshell.EntityInstance): boolean {
    return (item.isA("IfcBooleanResult") || item.isA("IfcCsgPrimitive3D") || item.isA("IfcHalfSpaceSolid") || item.isA("IfcSolidModel") || item.isA("IfcTessellatedFaceSet"));
  }

  let hasBoolean = false;
  let remainingItems = [];
  for (item of representation.Items) {
    if (item.isA("IfcBooleanResult")) {
      hasBoolean = true;
    }
    if (((item !== preferredItem) && isOperand(item))) {
      remainingItems.push(item);
    }
  }
  if (!(hasBoolean)) {
    const result = util_representation.guessType(representation.Items);
    if (result) {
      representation.RepresentationType = result;
      return true;
    }
    return false;
  }
  if (!(preferredItem)) {
    for (i of remainingItems) {
      if (i.isA("IfcBooleanResult")) {
        preferredItem = i;
        break;
      }
    }
    if (((t: any) => !(t) ? t : remainingItems)(!(preferredItem))?.length > 0) {
      preferredItem = remainingItems[0];
    }
  }
  if (remainingItems.includes(preferredItem)) {
    remainingItems = remainingItems.filter((i: any) => (i !== preferredItem));
  }
  if (remainingItems.length > 0) {
    api_geometry_add_boolean.addBoolean(file, preferredItem, remainingItems, { operator: "UNION" });
    representation.Items = representation.Items.filter((i: any) => !remainingItems.includes(i));
  }
  representation.RepresentationType = util_representation.guessType(representation.Items);
  if ((representation.RepresentationType === "CSG")) {
    return true;
  }
  return false;
}
