// Transpiled from src/ifcopenshell-python/ifcopenshell/api/context/remove_context.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeRepresentation } from "../../api/geometry/remove_representation.js";
import { unassignRepresentation } from "../../api/geometry/unassign_representation.js";
import { getElementsByRepresentation, removeDeep2, replaceAttribute } from "../../util/element.js";

export function removeContext(file: ifcopenshell.File, context: ifcopenshell.EntityInstance): void {
  for (const subcontext of context.HasSubContexts) {
    removeContext(file, subcontext);
  }
  if (("ParentContext" in Object(context) ? context["ParentContext"] : null)) {
    const new_ = context.ParentContext;
    for (const inverse of file.getInverse(context)) {
      if (inverse.isA("IfcCoordinateOperation")) {
        inverse.SourceCRS = inverse.TargetCRS;
        removeDeep2(file, inverse);
      } else {
        replaceAttribute(inverse, context, new_);
      }
    }
    file.remove(context);
  } else {
    const representationsInContext = context.RepresentationsInContext;
    file.remove(context);
    for (const rep of representationsInContext) {
      for (const element of getElementsByRepresentation(file, rep)) {
        unassignRepresentation(file, element, rep);
      }
      removeRepresentation(file, rep);
    }
  }
}
