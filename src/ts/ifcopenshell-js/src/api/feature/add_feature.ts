// Transpiled from src/ifcopenshell-python/ifcopenshell/api/feature/add_feature.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as util_element from "../../util/element.js";
import * as util_placement from "../../util/placement.js";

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
      return api_aggregate_assign_object.assignObject(file, [feature], element);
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
        util_element.removeDeep2(file, history);
      }
    }
  }
  const rel = file.create(ifcClass, [ifcopenshell.guid.new(), api_owner_create_owner_history.createOwnerHistory(file), null, null, element, ((ifcClass === "IfcRelAdheresToElement") ? [feature] : feature)]);
  if (((placement = feature.ObjectPlacement) && placement.isA("IfcLocalPlacement"))) {
    api_geometry_edit_object_placement.editObjectPlacement(file, feature, { matrix: util_placement.getPlacement({ placement }), isSi: false });
  }
  return rel;
}
