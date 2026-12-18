// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/copy_structural_load_case.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { createEntity } from "../../api/root/create_entity.js";
import { assignStructuralLoadGroup } from "../../api/structural/assign_structural_load_group.js";
import { copy as elementCopy, copyDeep } from "../../util/element.js";
import { getLoadCaseCombinations } from "../../util/structural.js";

export function copyStructuralLoadCase(file: ifcopenshell.File, loadCase: ifcopenshell.EntityInstance, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, } = options;
  const copy = copyLoadGroup(file, loadCase);
  const combinations = getLoadCaseCombinations(loadCase);
  for (const model of ((other: Set<any>) => new Set<any>([...new Set<any>(Array.from<any>([...combinations.keys()]).flatMap((combination: any) => Array.from<any>(combination.LoadGroupFor).map((m: any) => (m))))].filter((v: any) => !other.has(v))))(new Set<any>(new Set<any>(copy.LoadGroupFor)))) {
    assignStructuralLoadGroup(file, [copy], model);
  }
  copy.Name = ((name != null) ? name : getCopyName(file, (loadCase.Name || "Unnamed")));
  return copy;
}

export function getCopyName(file: ifcopenshell.File, name: string): string {
  let copyName: any, i: any;
  const names = new Set<any>(Array.from<any>(file.byType("IfcStructuralLoadGroup")).map((group: any) => (group.Name)));
  [copyName, i] = [`${name} (copy)`, 2];
  while (names.has(copyName)) {
    [copyName, i] = [`${name} (copy ${i})`, (i + 1)];
  }
  return copyName;
}

export function copyLoadGroup(file: ifcopenshell.File, group: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const copy = elementCopy(file, group);
  copyPsets(file, group, copy);
  for (const model of group.LoadGroupFor) {
    assignStructuralLoadGroup(file, [copy], model);
  }
  for (const rel of group.IsGroupedBy) {
    const members = [];
    for (const member of rel.RelatedObjects) {
      if (member.isA("IfcStructuralActivity")) {
        members.push(copyActivity(file, member));
      } else if (member.isA("IfcStructuralLoadGroup")) {
        members.push(copyLoadGroup(file, member));
      }
    }
    if (members.length > 0) {
      const newRel = elementCopy(file, rel);
      newRel.RelatedObjects = members;
      newRel.RelatingGroup = copy;
    }
  }
  return copy;
}

export function copyActivity(file: ifcopenshell.File, activity: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const copy = elementCopy(file, activity);
  if (copy.ObjectPlacement) {
    copy.ObjectPlacement = copyDeep(file, copy.ObjectPlacement, { exclude: ["IfcObjectPlacement"] });
  }
  if (copy.Representation) {
    copy.Representation = copyDeep(file, copy.Representation, { exclude: ["IfcRepresentationContext"] });
  }
  for (const rel of activity.AssignedToStructuralItem) {
    const newRel = createEntity(file, { ifcClass: "IfcRelConnectsStructuralActivity" });
    newRel.RelatingElement = rel.RelatingElement;
    newRel.RelatedStructuralActivity = copy;
  }
  copyPsets(file, activity, copy);
  return copy;
}

export function copyPsets(file: ifcopenshell.File, element: ifcopenshell.EntityInstance, copy: ifcopenshell.EntityInstance): void {
  for (const rel of element.IsDefinedBy) {
    if (rel.isA("IfcRelDefinesByProperties")) {
      const newRel = elementCopy(file, rel);
      newRel.RelatedObjects = [copy];
      newRel.RelatingPropertyDefinition = copyDeep(file, rel.RelatingPropertyDefinition);
    }
  }
}
