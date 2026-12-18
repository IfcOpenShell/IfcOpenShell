// Transpiled from src/ifcopenshell-python/ifcopenshell/api/feature/add_feature.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignObject } from "../../api/aggregate/assign_object.js";
import { editObjectPlacement } from "../../api/geometry/edit_object_placement.js";
import { createOwnerHistory } from "../../api/owner/create_owner_history.js";
import { removeDeep2 } from "../../util/element.js";
import { getPlacement } from "../../util/placement.js";

export function addFeature(file: ifcopenshell.File, feature: ifcopenshell.EntityInstance, element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let ifcClass: any, placement: any, rels: any;
  if (feature.isA("IfcFeatureElementSubtraction")) {
    rels = feature.VoidsElements;
    ifcClass = "IfcRelVoidsElement";
  } else if (feature.isA("IfcFeatureElementAddition")) {
    rels = feature.ProjectsElements;
    ifcClass = "IfcRelProjectsElement";
  } else if (feature.isA("IfcSurfaceFeature")) {
    if ((file.schema() === "IFC4")) {
      return assignObject(file, [feature], element);
    }
    rels = feature.AdheresToElement;
    ifcClass = "IfcRelAdheresToElement";
  } else {
    if (!(false)) throw new Error(String(feature));
  }
  if (rels.length > 0) {
    if (((rels[0].get(4) as any) === element)) {
      return rels[0];
    } else if (((ifcClass === "IfcRelAdheresToElement") && (rels[0].RelatedSurfaceFeatures.length !== 1))) {
      rels[0].RelatedSurfaceFeatures = Array.from<any>(((other: Set<any>) => new Set<any>([...new Set<any>(rels[0].RelatedSurfaceFeatures)].filter((v: any) => !other.has(v))))(new Set<any>(new Set<any>([feature]))));
    } else {
      const history = rels[0].OwnerHistory;
      file.remove(rels[0]);
      if (history) {
        removeDeep2(file, history);
      }
    }
  }
  const rel = file.create(ifcClass, [ifcopenshell.guid.new(), createOwnerHistory(file), null, null, element, ((ifcClass === "IfcRelAdheresToElement") ? [feature] : feature)]);
  if (((placement = feature.ObjectPlacement) && placement.isA("IfcLocalPlacement"))) {
    editObjectPlacement(file, feature, { matrix: getPlacement({ placement }), isSi: false });
  }
  return rel;
}
