// Transpiled from src/ifcopenshell-python/ifcopenshell/api/feature/remove_feature.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignObject } from "../../api/aggregate/unassign_object.js";
import { removeProduct } from "../../api/root/remove_product.js";
import { removeDeep2 } from "../../util/element.js";

export function removeFeature(file: ifcopenshell.File, feature: ifcopenshell.EntityInstance): void {
  let history: any, rel: any, rels: any;
  if (feature.isA("IfcFeatureElementSubtraction")) {
    rels = feature.VoidsElements;
  } else if (feature.isA("IfcFeatureElementAddition")) {
    rels = feature.ProjectsElements;
  } else if (feature.isA("IfcSurfaceFeature")) {
    if ((file.schema() === "IFC4")) {
      unassignObject(file, [feature]);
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
      removeDeep2(file, history);
    }
  }
  if (feature.isA("IfcOpeningElement")) {
    for (rel of feature.HasFillings) {
      history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        removeDeep2(file, history);
      }
    }
  }
  removeProduct(file, feature);
}
