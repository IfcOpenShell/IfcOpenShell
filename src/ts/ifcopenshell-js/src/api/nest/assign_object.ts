// Transpiled from src/ifcopenshell-python/ifcopenshell/api/nest/assign_object.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignObject } from "../../api/aggregate/unassign_object.js";
import { createOwnerHistory } from "../../api/owner/create_owner_history.js";
import { updateOwnerHistory } from "../../api/owner/update_owner_history.js";
import { unassignContainer } from "../../api/spatial/unassign_container.js";
import { removeDeep2 } from "../../util/element.js";

export function assignObject(file: ifcopenshell.File, relatedObjects: Array<ifcopenshell.EntityInstance>, relatingObject: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let curRelatedObjects: any, isNestedBy: any, objectRel: any, objectsWithNests: any, objectsWithoutNests: any, previousNestsRels: any;
  const settings: any = ({ "related_objects": relatedObjects, "relating_object": relatingObject });
  if (!(relatedObjects.length > 0)) {
    return null;
  }
  const ifc2x3 = (file.schema() === "IFC2X3");
  const relatedObjectsSet = new Set<any>(relatedObjects);
  if (ifc2x3) {
    isNestedBy = (Array.from<any>(relatingObject.IsDecomposedBy).filter((i: any) => i.isA("IfcRelNests"))[0] ?? null);
  } else {
    isNestedBy = (Array.from<any>(relatingObject.IsNestedBy)[0] ?? null);
  }
  previousNestsRels = new Set<any>();
  objectsWithoutNests = [];
  objectsWithNests = [];
  for (const object of relatedObjectsSet) {
    if (ifc2x3) {
      objectRel = (Array.from<any>(object.Decomposes).filter((i: any) => i.isA("IfcRelNests"))[0] ?? null);
    } else {
      objectRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(object.Nests[Symbol.iterator]().next());
    }
    if ((objectRel == null)) {
      objectsWithoutNests.push(object);
      continue;
    }
    if ((objectRel !== isNestedBy)) {
      previousNestsRels.add(objectRel);
      objectsWithNests.push(object);
    }
  }
  const objectsToChange = [...objectsWithoutNests, ...objectsWithNests];
  if (!(objectsToChange.length > 0)) {
    return isNestedBy;
  }
  const possiblyContained = objectsWithoutNests.filter((o: any) => ("ContainedInStructure" in Object(o)));
  unassignContainer(file, possiblyContained);
  unassignObject(file, objectsWithoutNests);
  for (const nests of previousNestsRels) {
    curRelatedObjects = nests.RelatedObjects.filter((o: any) => !relatedObjectsSet.has(o));
    if (curRelatedObjects.length > 0) {
      nests.RelatedObjects = Array.from<any>(curRelatedObjects);
      updateOwnerHistory(file, nests);
    } else {
      const history = nests.OwnerHistory;
      file.remove(nests);
      if (history) {
        removeDeep2(file, history);
      }
    }
  }
  if (isNestedBy) {
    curRelatedObjects = Array.from<any>(isNestedBy.RelatedObjects);
    const curRelatedObjectsSet = new Set<any>(curRelatedObjects);
    isNestedBy.RelatedObjects = [...curRelatedObjects, ...relatedObjects.filter((o: any) => !curRelatedObjectsSet.has(o))];
    updateOwnerHistory(file, isNestedBy);
  } else {
    isNestedBy = file.create("IfcRelNests", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": createOwnerHistory(file), "RelatedObjects": relatedObjects, "RelatingObject": relatingObject }) });
  }
  return isNestedBy;
}
