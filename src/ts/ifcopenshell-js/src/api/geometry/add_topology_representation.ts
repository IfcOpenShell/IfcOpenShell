// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_topology_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export const _ITEM_TYPE_TO_REP_TYPE: any = ({ "IfcVertex": "Vertex", "IfcEdge": "Edge", "IfcPath": "Path", "IfcFace": "Face", "IfcClosedShell": "Shell", "IfcOpenShell": "Shell" });

export function addTopologyRepresentation(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, item: ifcopenshell.EntityInstance, options: { representationIdentifier?: string; representationType?: any; } = {}): ifcopenshell.EntityInstance {
  let { representationIdentifier = null, representationType = null, } = options;
  let ifcClass: any, repType: any;
  if ((representationIdentifier == null)) {
    representationIdentifier = context.ContextIdentifier;
  }
  if ((representationType == null)) {
    loop83: {
      for ([ifcClass, repType] of Object.entries<any>(_ITEM_TYPE_TO_REP_TYPE)) {
        if (item.isA(ifcClass)) {
          representationType = repType;
          break loop83;
        }
      }
      representationType = "Undefined";
    }
  }
  return file.create("IfcTopologyRepresentation", [context, representationIdentifier, representationType, [item]]);
}
