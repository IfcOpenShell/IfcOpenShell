// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/disconnect_path.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function disconnectPath(file: ifcopenshell.File, options: { element?: ifcopenshell.EntityInstance | null; connectionType?: string; relatingElement?: ifcopenshell.EntityInstance | null; relatedElement?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { element = null, connectionType = null, relatingElement = null, relatedElement = null, } = options;
  let connections: any;
  if ((connectionType && element)) {
    connections = [...element.ConnectedTo.filter((r: any) => (r.isA("IfcRelConnectsPathElements") && (r.RelatingConnectionType === connectionType))), ...element.ConnectedFrom.filter((r: any) => (r.isA("IfcRelConnectsPathElements") && (r.RelatedConnectionType === connectionType)))];
  } else if (relatedElement) {
    connections = relatingElement.ConnectedTo.filter((r: any) => (r.isA("IfcRelConnectsPathElements") && (r.RelatedElement === relatedElement)));
  } else {
    throw new Error(`Either provide \`element\` and \`connection_type\`, or provide \`relating_element\` and \`related_element\`. Got: element=${element}, connection_type=${connectionType}, relating_element=${relatingElement}, related_element=${relatedElement}.`);
  }
  for (const connection of new Set<any>(connections)) {
    const history = connection.OwnerHistory;
    file.remove(connection);
    if (history) {
      util_element.removeDeep2(file, history);
    }
  }
}
