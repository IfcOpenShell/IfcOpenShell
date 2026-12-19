// Transpiled from src/ifcopenshell-python/ifcopenshell/api/type/assign_type.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignMaterial } from "../../api/material/assign_material.js";
import { createOwnerHistory } from "../../api/owner/create_owner_history.js";
import { updateOwnerHistory } from "../../api/owner/update_owner_history.js";
import { mapTypeRepresentations } from "../../api/type/map_type_representations.js";
import { getMaterial, getPredefinedType, removeDeep2 } from "../../util/element.js";
import { getApplicableEntities, isApplicable } from "../../util/type.js";

export function assignType(file: ifcopenshell.File, relatedObjects: Array<ifcopenshell.EntityInstance>, relatingType: ifcopenshell.EntityInstance, options: { shouldMapRepresentations?: any; } = {}): ifcopenshell.EntityInstance | null {
  let { shouldMapRepresentations = true, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(relatedObjects, relatingType, shouldMapRepresentations);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(relatedObjects: Array<ifcopenshell.EntityInstance>, relatingType: ifcopenshell.EntityInstance, shouldMapRepresentations: boolean): any {
    let obj: any, objectRel: any, objectsWithTypes: any, objectsWithoutTypes: any, previousTypesRels: any, types: any;
    if (!(relatedObjects.length > 0)) {
      return null;
    }
    const mismatchedClasses = [...new Set<any>(Array.from<any>(relatedObjects).filter((o: any) => !(isApplicable(relatingType, o))).map((o: any) => (o.isA())))].sort((a: any, b: any) => { const x = (a), y = (b); return x < y ? -1 : x > y ? 1 : 0; });
    if (mismatchedClasses.length > 0) {
      const allowedOccurrences = [...new Set<any>(Array.from<any>(getApplicableEntities(relatingType)).map((o: any) => (o.ifc_class)))].sort((a: any, b: any) => { const x = (a), y = (b); return x < y ? -1 : x > y ? 1 : 0; });
      throw new Error(`${relatingType.isA()} cannot type ${mismatchedClasses.join(", ")} in schema ${this.file.schema()} (allowed occurrence classes: ${(allowedOccurrences.join(", ") || "<none>")})`);
    }
    const ifc2x3 = (this.file.schema() === "IFC2X3");
    const relatedObjectsSet = new Set<any>(relatedObjects);
    if (ifc2x3) {
      types = ((r: IteratorResult<any>) => (r.done ? null : r.value))(relatingType.ObjectTypeOf[Symbol.iterator]().next());
    } else {
      types = ((r: IteratorResult<any>) => (r.done ? null : r.value))(relatingType.Types[Symbol.iterator]().next());
    }
    previousTypesRels = new Set<any>();
    objectsWithoutTypes = [];
    objectsWithTypes = [];
    for (obj of relatedObjectsSet) {
      if (ifc2x3) {
        objectRel = (Array.from<any>(obj.IsDefinedBy).filter((i: any) => i.isA("IfcRelDefinesByType"))[0] ?? null);
      } else {
        objectRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(obj.IsTypedBy[Symbol.iterator]().next());
      }
      if ((objectRel == null)) {
        objectsWithoutTypes.push(obj);
        continue;
      }
      if ((objectRel !== types)) {
        previousTypesRels.add(objectRel);
        objectsWithTypes.push(obj);
      }
    }
    const objectsToChange = [...objectsWithoutTypes, ...objectsWithTypes];
    if (!(objectsToChange.length > 0)) {
      return types;
    }
    for (const isTypedBy of previousTypesRels) {
      const curRelatedObjects = ((other: Set<any>) => new Set<any>([...new Set<any>(isTypedBy.RelatedObjects)].filter((v: any) => !other.has(v))))(new Set<any>(relatedObjectsSet));
      if ((curRelatedObjects?.size ?? 0) > 0) {
        isTypedBy.RelatedObjects = Array.from<any>(curRelatedObjects);
        updateOwnerHistory(this.file, isTypedBy);
      } else {
        const history = isTypedBy.OwnerHistory;
        this.file.remove(isTypedBy);
        if (history) {
          removeDeep2(this.file, history);
        }
      }
    }
    if (types) {
      types.RelatedObjects = Array.from<any>(new Set<any>([...new Set<any>(types.RelatedObjects), ...relatedObjectsSet]));
      updateOwnerHistory(this.file, types);
    } else {
      types = this.file.create("IfcRelDefinesByType", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: createOwnerHistory(this.file), RelatedObjects: Array.from<any>(relatedObjectsSet), RelatingType: relatingType });
    }
    if (shouldMapRepresentations) {
      if (("RepresentationMaps" in Object(relatingType) ? relatingType["RepresentationMaps"] : null)?.length > 0) {
        for (const relatedObject of objectsToChange) {
          mapTypeRepresentations(this.file, relatedObject, relatingType);
        }
      }
      this.mapMaterialUsages(objectsToChange, relatingType);
    }
    const predefinedType = getPredefinedType(relatingType);
    if (((predefinedType !== "NOTDEFINED") && (predefinedType != null))) {
      for (obj of relatedObjectsSet) {
        obj.ObjectType = null;
        if (("PredefinedType" in Object(obj))) {
          obj.PredefinedType = null;
        }
      }
    }
    return types;
  }

  mapMaterialUsages(relatedObjects: Array<ifcopenshell.EntityInstance>, relatingType: ifcopenshell.EntityInstance): void {
    const typeMaterial = getMaterial(relatingType);
    if (!(typeMaterial)) {
      return null;
    }
    const ifcClass = typeMaterial.isA();
    if (["IfcMaterialLayerSet", "IfcMaterialProfileSet"].includes(ifcClass as any)) {
      assignMaterial(this.file, relatedObjects, { type: `${ifcClass}Usage` });
    }
  }

}
