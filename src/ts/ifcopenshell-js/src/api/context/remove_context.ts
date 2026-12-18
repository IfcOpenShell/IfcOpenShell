// Transpiled from src/ifcopenshell-python/ifcopenshell/api/context/remove_context.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_remove_representation from "../../api/geometry/remove_representation.js";
import * as api_geometry_unassign_representation from "../../api/geometry/unassign_representation.js";
import * as util_element from "../../util/element.js";

export function removeContext(file: ifcopenshell.File, context: ifcopenshell.EntityInstance): void {
  for (const subcontext of context.HasSubContexts) {
    removeContext(file, subcontext);
  }
  if (("ParentContext" in Object(context) ? context["ParentContext"] : null)) {
    const new_ = context.ParentContext;
    for (const inverse of file.getInverse(context)) {
      if (inverse.isA("IfcCoordinateOperation")) {
        inverse.SourceCRS = inverse.TargetCRS;
        util_element.removeDeep2(file, inverse);
      } else {
        util_element.replaceAttribute(inverse, context, new_);
      }
    }
    file.remove(context);
  } else {
    const representationsInContext = context.RepresentationsInContext;
    file.remove(context);
    for (const rep of representationsInContext) {
      for (const element of util_element.getElementsByRepresentation(file, rep)) {
        api_geometry_unassign_representation.unassignRepresentation(file, element, rep);
      }
      api_geometry_remove_representation.removeRepresentation(file, rep);
    }
  }
}
