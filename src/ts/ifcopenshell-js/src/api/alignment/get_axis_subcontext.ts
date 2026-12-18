// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/get_axis_subcontext.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addContext } from "../../api/context/add_context.js";
import { getContext } from "../../util/representation.js";

export function getAxisSubcontext(file: ifcopenshell.File): ifcopenshell.EntityInstance {
  let axisGeomSubcontext = getContext(file, "Model", { subcontext: "Axis", targetView: "MODEL_VIEW" });
  if ((axisGeomSubcontext == null)) {
    const geometricRepresentationContext = addContext(file, { contextType: "Model" });
    axisGeomSubcontext = addContext(file, { contextType: "Model", contextIdentifier: "Axis", targetView: "MODEL_VIEW", parent: geometricRepresentationContext });
  }
  return axisGeomSubcontext;
}
