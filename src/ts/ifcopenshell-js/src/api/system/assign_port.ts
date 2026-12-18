// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/assign_port.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_placement from "../../util/placement.js";

export function assignPort(file: ifcopenshell.File, element: ifcopenshell.EntityInstance, port: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(element, port);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(element: ifcopenshell.EntityInstance, port: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    let rel: any;
    this.element = element;
    this.port = port;
    if ((this.file.schema() === "IFC2X3")) {
      return this.executeIfc2x3();
    }
    const rels = (this.element.IsNestedBy ?? []);
    for (rel of rels) {
      if (rel.RelatedObjects.includes(this.port)) {
        return rel;
      }
    }
    if (rels.length > 0) {
      rel = rels[0];
      const relatedObjects = ((t: any) => ((t?.size ?? 0) > 0) ? t : new Set<any>())(new Set<any>(rel.RelatedObjects));
      relatedObjects.add(this.port);
      rel.RelatedObjects = Array.from<any>(relatedObjects);
      api_owner_update_owner_history.updateOwnerHistory(this.file, rel);
    } else {
      rel = this.file.create("IfcRelNests", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), RelatedObjects: [this.port], RelatingObject: this.element });
    }
    this.updatePortPlacement();
    return rel;
  }

  executeIfc2x3(): ifcopenshell.EntityInstance {
    let rel: any;
    for (rel of (this.element.HasPorts ?? [])) {
      if ((rel.RelatingPort === this.port)) {
        return rel;
      }
    }
    rel = this.file.create("IfcRelConnectsPortToElement", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), RelatingPort: this.port, RelatedElement: this.element });
    this.updatePortPlacement();
    return rel;
  }

  updatePortPlacement(): void {
    const placement = ("ObjectPlacement" in Object(this.port) ? this.port["ObjectPlacement"] : null);
    if ((placement && placement.isA("IfcLocalPlacement"))) {
      api_geometry_edit_object_placement.editObjectPlacement(this.file, this.port, { matrix: util_placement.getPlacement({ placement: this.port.ObjectPlacement }), isSi: false });
    }
  }

}
