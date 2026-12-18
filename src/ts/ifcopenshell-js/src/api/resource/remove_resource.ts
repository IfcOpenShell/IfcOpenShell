// Transpiled from src/ifcopenshell-python/ifcopenshell/api/resource/remove_resource.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_resource_remove_resource_quantity from "../../api/resource/remove_resource_quantity.js";
import * as api_resource_unassign_resource from "../../api/resource/unassign_resource.js";
import * as util_element from "../../util/element.js";

export function removeResource(file: ifcopenshell.File, resource: ifcopenshell.EntityInstance): void {
  let history: any, relatedObject: any, relatedObjects: any, usage: any;
  const settings: any = ({ "resource": resource });
  function removeConsiderHistory(root: ifcopenshell.EntityInstance): void {
    const history = root.OwnerHistory;
    file.remove(root);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }

  for (const inverse of file.getInverse(settings["resource"])) {
    if (inverse.isA("IfcRelNests")) {
      if ((inverse.RelatingObject === settings["resource"])) {
        relatedObjects = inverse.RelatedObjects;
        removeConsiderHistory(inverse);
        for (relatedObject of relatedObjects) {
          removeResource(file, relatedObject);
        }
      } else if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedObjects, [resource])) {
        removeConsiderHistory(inverse);
      }
    } else if (inverse.isA("IfcRelAssignsToControl")) {
      if ((inverse.RelatedObjects.length === 1)) {
        removeConsiderHistory(inverse);
      } else {
        relatedObjects = Array.from<any>(inverse.RelatedObjects);
        ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(relatedObjects, relatedObjects.indexOf(settings["resource"]));
        inverse.RelatedObjects = relatedObjects;
      }
    } else if (inverse.isA("IfcRelAssignsToResource")) {
      if ((inverse.RelatingResource === settings["resource"])) {
        for (relatedObject of inverse.RelatedObjects) {
          api_resource_unassign_resource.unassignResource(file, settings["resource"], relatedObject);
        }
      } else if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedObjects, [resource])) {
        removeConsiderHistory(inverse);
      }
    }
  }
  if ((usage = ("Usage" in Object(settings["resource"]) ? settings["resource"]["Usage"] : null))) {
    file.remove(usage);
  }
  if (settings["resource"].BaseQuantity) {
    api_resource_remove_resource_quantity.removeResourceQuantity(file, settings["resource"]);
  }
  removeConsiderHistory(resource);
}
