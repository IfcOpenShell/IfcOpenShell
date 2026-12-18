// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/disconnect_port.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function disconnectPort(file: ifcopenshell.File, port: ifcopenshell.EntityInstance): void {
  let rels = (port.ConnectedTo ?? []);
  rels.push(...(port.ConnectedFrom ?? []));
  for (const rel of rels) {
    rel.RelatingPort.FlowDirection = null;
    rel.RelatedPort.FlowDirection = null;
    const history = rel.OwnerHistory;
    file.remove(rel);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
}
