// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_activity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";

export function addStructuralActivity(file: ifcopenshell.File, appliedLoad: ifcopenshell.EntityInstance, structuralMember: ifcopenshell.EntityInstance, options: { ifcClass?: string; predefinedType?: string; globalOrLocal?: string; projectedOrTrue?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcStructuralPlanarAction", predefinedType = "CONST", globalOrLocal = "GLOBAL_COORDS", projectedOrTrue = null, } = options;
  if ((projectedOrTrue != null)) {
    const schema: any = ifcopenshell.schemaByName(file.schemaIdentifier());
    const attributes: any = Array.from<any>(schema.declarationByName(ifcClass).asEntity().allAttributes()).map((a: any) => (a.name()));
    if (!attributes.includes("ProjectedOrTrue")) {
      throw new Error(`${ifcClass} has no ProjectedOrTrue: only loads on curves and surfaces have`);
    }
    if (((projectedOrTrue === "PROJECTED_LENGTH") && (globalOrLocal === "LOCAL_COORDS"))) {
      throw new Error("A load per projected length or area must be in global coordinates");
    }
  }
  const activity = api_root_create_entity.createEntity(file, { ifcClass, predefinedType });
  activity.AppliedLoad = appliedLoad;
  activity.GlobalOrLocal = globalOrLocal;
  if ((projectedOrTrue != null)) {
    activity.ProjectedOrTrue = projectedOrTrue;
  }
  const rel = api_root_create_entity.createEntity(file, { ifcClass: "IfcRelConnectsStructuralActivity" });
  rel.RelatingElement = structuralMember;
  rel.RelatedStructuralActivity = activity;
  return activity;
}
