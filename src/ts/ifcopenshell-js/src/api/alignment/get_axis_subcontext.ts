// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_axis_subcontext.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_context_add_context from "../../api/context/add_context.js";
import * as util_representation from "../../util/representation.js";

export function getAxisSubcontext(file: ifcopenshell.File): ifcopenshell.EntityInstance {
  let axisGeomSubcontext = util_representation.getContext(file, "Model", { subcontext: "Axis", targetView: "MODEL_VIEW" });
  if ((axisGeomSubcontext == null)) {
    const geometricRepresentationContext = api_context_add_context.addContext(file, { contextType: "Model" });
    axisGeomSubcontext = api_context_add_context.addContext(file, { contextType: "Model", contextIdentifier: "Axis", targetView: "MODEL_VIEW", parent: geometricRepresentationContext });
  }
  return axisGeomSubcontext;
}
