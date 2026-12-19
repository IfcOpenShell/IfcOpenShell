// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_activity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editStructuralActivity(file: ifcopenshell.File, activity: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  const globalOrLocal = ((d: any, k: any) => (k in Object(d) ? d[k] : activity.GlobalOrLocal))(attributes, "GlobalOrLocal");
  const projectedOrTrue = ((d: any, k: any) => (k in Object(d) ? d[k] : ("ProjectedOrTrue" in Object(activity) ? activity["ProjectedOrTrue"] : null)))(attributes, "ProjectedOrTrue");
  if (((globalOrLocal === "LOCAL_COORDS") && (projectedOrTrue === "PROJECTED_LENGTH"))) {
    if (((attributes["ProjectedOrTrue"] ?? null) === "PROJECTED_LENGTH")) {
      throw new Error("A load per projected length or area must be in global coordinates");
    }
    attributes = ({ ...attributes, ...({ "ProjectedOrTrue": "TRUE_LENGTH" }) });
  }
  for (const [name, value] of Object.entries<any>(attributes)) {
    (activity[name] = value);
  }
}
