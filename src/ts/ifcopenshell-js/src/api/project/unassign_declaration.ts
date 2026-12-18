// Transpiled from src/ifcopenshell-python/ifcopenshell/api/project/unassign_declaration.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function unassignDeclaration(file: ifcopenshell.File, definitions: any, relatingContext: ifcopenshell.EntityInstance): void {
  let rel: any;
  const settings: any = ({ "definitions": definitions, "relating_context": relatingContext });
  definitions = new Set<any>(settings["definitions"]);
  const rels = new Set<any>(Array.from<any>(definitions).filter((obj: any) => (rel = ((r: IteratorResult<any>) => (r.done ? null : r.value))(obj.HasContext[Symbol.iterator]().next()))).map((obj: any) => (rel)));
  for (rel of rels) {
    const relatedDefinitions = ((other: Set<any>) => new Set<any>([...new Set<any>(rel.RelatedDefinitions)].filter((v: any) => !other.has(v))))(new Set<any>(definitions));
    if ((relatedDefinitions?.size ?? 0) > 0) {
      rel.RelatedDefinitions = Array.from<any>(relatedDefinitions);
      api_owner_update_owner_history.updateOwnerHistory(file, rel);
    } else {
      const history = rel.OwnerHistory;
      file.remove(rel);
      if (history) {
        util_element.removeDeep2(file, history);
      }
    }
  }
}
