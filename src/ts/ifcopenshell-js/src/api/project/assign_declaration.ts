// Transpiled from src/ifcopenshell-python/ifcopenshell/api/project/assign_declaration.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function assignDeclaration(file: ifcopenshell.File, definitions: Array<ifcopenshell.EntityInstance>, relatingContext: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let allDeclares: any, hasContext: any, objectRel: any, objectsWithContexts: any, objectsWithoutContexts: any, previousDeclaresRels: any;
  allDeclares = relatingContext.Declares;
  const definitionsSet = new Set<any>(definitions);
  previousDeclaresRels = new Set<any>();
  objectsWithoutContexts = [];
  objectsWithContexts = [];
  for (const definition of definitionsSet) {
    hasContext = ("HasContext" in Object(definition) ? definition["HasContext"] : null);
    if ((hasContext == null)) {
      continue;
    }
    objectRel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(hasContext[Symbol.iterator]().next());
    if ((objectRel == null)) {
      objectsWithoutContexts.push(definition);
      continue;
    }
    if (!allDeclares.includes(objectRel)) {
      previousDeclaresRels.add(objectRel);
      objectsWithContexts.push(definition);
    }
  }
  const objectsToChange = [...objectsWithoutContexts, ...objectsWithContexts];
  if (!(objectsToChange.length > 0)) {
    return null;
  }
  for (hasContext of previousDeclaresRels) {
    const relatedDefinitions = ((other: Set<any>) => new Set<any>([...new Set<any>(hasContext.RelatedDefinitions)].filter((v: any) => !other.has(v))))(new Set<any>(new Set<any>(objectsWithContexts)));
    if ((relatedDefinitions?.size ?? 0) > 0) {
      hasContext.RelatedDefinitions = Array.from<any>(relatedDefinitions);
      api_owner_update_owner_history.updateOwnerHistory(file, hasContext);
    } else {
      const history = hasContext.OwnerHistory;
      file.remove(hasContext);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
  let declares = ((r: IteratorResult<any>) => (r.done ? null : r.value))(allDeclares[Symbol.iterator]().next());
  if (declares) {
    declares.RelatedDefinitions = Array.from<any>(new Set<any>([...new Set<any>(declares.RelatedDefinitions), ...new Set<any>(objectsToChange)]));
    api_owner_update_owner_history.updateOwnerHistory(file, declares);
  } else {
    declares = file.create("IfcRelDeclares", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "RelatedDefinitions": Array.from<any>(objectsToChange), "RelatingContext": relatingContext }) });
  }
  return declares;
}
