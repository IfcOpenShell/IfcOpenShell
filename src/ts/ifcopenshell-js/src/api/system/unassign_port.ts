// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/unassign_port.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignPort(file: ifcopenshell.File, element: ifcopenshell.EntityInstance, port: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(element, port); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(element: ifcopenshell.EntityInstance, port: ifcopenshell.EntityInstance): void {
    if ((this.file.schema() === "IFC2X3")) {
      this.element = element;
      this.port = port;
      { this.executeIfc2x3(); return; }
    }
    for (const rel of (element.IsNestedBy ?? [])) {
      if (rel.RelatedObjects.includes(port)) {
        if ((rel.RelatedObjects.length === 1)) {
          const history = rel.OwnerHistory;
          this.file.remove(rel);
          if (history) {
            util_element.removeDeep2(this.file, history);
          }
          return null;
        }
        const relatedObjects = ((t: any) => ((t?.size ?? 0) > 0) ? t : new Set<any>())(new Set<any>(rel.RelatedObjects));
        relatedObjects.delete(port);
        rel.RelatedObjects = Array.from<any>(relatedObjects);
        api_owner_update_owner_history.updateOwnerHistory(this.file, rel);
      }
    }
  }

  executeIfc2x3(): void {
    for (const rel of (this.element.HasPorts ?? [])) {
      if ((rel.RelatingPort === this.port)) {
        const history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
        return null;
      }
    }
  }

}
