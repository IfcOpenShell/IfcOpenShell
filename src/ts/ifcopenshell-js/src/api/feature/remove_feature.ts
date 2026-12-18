// Transpiled from src/ifcopenshell-python/ifcopenshell/api/feature/remove_feature.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_unassign_object from "../../api/aggregate/unassign_object.js";
import * as api_root_remove_product from "../../api/root/remove_product.js";
import * as util_element from "../../util/element.js";

export function removeFeature(file: ifcopenshell.File, feature: ifcopenshell.EntityInstance): void {
  let history: any, rel: any, rels: any;
  if (feature.isA("IfcFeatureElementSubtraction")) {
    rels = feature.VoidsElements;
  } else if (feature.isA("IfcFeatureElementAddition")) {
    rels = feature.ProjectsElements;
  } else if (feature.isA("IfcSurfaceFeature")) {
    if ((file.schema() === "IFC4")) {
      api_aggregate_unassign_object.unassignObject(file, [feature]);
      rels = [];
    } else {
      rels = feature.ProjectsElements;
    }
  } else {
    if (!(false)) throw new Error(String(feature));
  }
  for (rel of rels) {
    history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
  if (feature.isA("IfcOpeningElement")) {
    for (rel of feature.HasFillings) {
      history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  api_root_remove_product.removeProduct(file, feature);
}
