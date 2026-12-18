// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_boolean.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function addBoolean(file: ifcopenshell.File, firstItem: ifcopenshell.EntityInstance, secondItems: Array<ifcopenshell.EntityInstance>, options: { operator?: string; } = {}): Array<ifcopenshell.EntityInstance> {
  let { operator = "DIFFERENCE", } = options;
  let inverse: any;
  function isOperand(item: ifcopenshell.EntityInstance): boolean {
    return (item.isA("IfcBooleanResult") || item.isA("IfcCsgPrimitive3D") || item.isA("IfcHalfSpaceSolid") || item.isA("IfcSolidModel") || item.isA("IfcTessellatedFaceSet"));
  }

  if (!(isOperand(firstItem))) {
    return [];
  }
  const originalFirstItem = firstItem;
  secondItems = secondItems.filter((i: any) => ((i !== firstItem) && isOperand(i)));
  while (true) {
    let isPartOfBoolean = false;
    for (inverse of file.getInverse(firstItem)) {
      if (inverse.isA("IfcBooleanResult")) {
        isPartOfBoolean = true;
        firstItem = inverse;
        if (((inverse.FirstOperand === originalFirstItem) && secondItems.includes(inverse.SecondOperand))) {
          ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(secondItems, secondItems.indexOf(inverse.SecondOperand));
        } else if (((inverse.SecondOperand === originalFirstItem) && secondItems.includes(inverse.FirstOperand))) {
          ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(secondItems, secondItems.indexOf(inverse.FirstOperand));
        }
        break;
      }
    }
    if (!(isPartOfBoolean)) {
      break;
    }
  }
  if (!(secondItems.length > 0)) {
    return [];
  }
  const toReplace = new Set<any>(Array.from<any>(file.getInverse(firstItem)).filter((i: any) => (i.isA("IfcShapeRepresentation") || i.isA("IfcBooleanResult"))));
  let first = firstItem;
  const booleans = [];
  for (const secondItem of secondItems) {
    if (first.isA("IfcTessellatedFaceSet")) {
      first.Closed = true;
    }
    if (secondItem.isA("IfcTessellatedFaceSet")) {
      secondItem.Closed = true;
    }
    if (((operator === "DIFFERENCE") && secondItem.isA("IfcHalfSpaceSolid") && (first.isA("IfcSweptAreaSolid") || first.isA("IfcSweptDiskSolid") || first.isA("IfcBooleanClippingResult")))) {
      first = file.create("IfcBooleanClippingResult", [operator, first, secondItem]);
    } else {
      first = file.create("IfcBooleanResult", [operator, first, secondItem]);
    }
    booleans.push(first);
  }
  for (inverse of toReplace) {
    util_element.replaceAttribute(inverse, firstItem, first);
  }
  return booleans;
}
