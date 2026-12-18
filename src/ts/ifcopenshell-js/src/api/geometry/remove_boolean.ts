// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/remove_boolean.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeBoolean(file: ifcopenshell.File, item: ifcopenshell.EntityInstance): void {
  let inverse: any;
  if (!(item.isA("IfcBooleanResult"))) {
    for (inverse of file.getInverse(item)) {
      if (inverse.isA("IfcBooleanResult")) {
        removeBoolean(file, inverse);
      }
    }
    return null;
  }
  const representations = [];
  const queue = Array.from<any>(file.getInverse(item));
  while (queue.length > 0) {
    inverse = queue.pop();
    if (inverse.isA("IfcShapeRepresentation")) {
      representations.push(inverse);
    } else if (inverse.isA("IfcBooleanResult")) {
      queue.push(...(file.getInverse(inverse) as any));
    } else if (inverse.isA("IfcCsgSolid")) {
      queue.push(...(file.getInverse(inverse) as any));
    }
  }
  const first = item.FirstOperand;
  const second = item.SecondOperand;
  for (inverse of file.getInverse(item)) {
    util_element.replaceAttribute(inverse, item, first);
  }
  for (const representation of new Set<any>(representations)) {
    representation.Items = [...Array.from<any>(representation.Items), ...[second]];
  }
  file.remove(item);
}
