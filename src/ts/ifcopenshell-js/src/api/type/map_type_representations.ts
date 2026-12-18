// Transpiled from src/ifcopenshell-python/ifcopenshell/api/type/map_type_representations.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { assignRepresentation } from "../../api/geometry/assign_representation.js";
import { mapRepresentation } from "../../api/geometry/map_representation.js";
import { removeRepresentation } from "../../api/geometry/remove_representation.js";
import { unassignRepresentation } from "../../api/geometry/unassign_representation.js";

export function mapTypeRepresentations(file: ifcopenshell.File, relatedObject: ifcopenshell.EntityInstance, relatingType: ifcopenshell.EntityInstance): void {
  let representation: any;
  if (!(relatingType.RepresentationMaps?.length > 0)) {
    return null;
  }
  let representations = [];
  if (relatedObject.Representation) {
    representations = relatedObject.Representation.Representations;
  }
  for (representation of representations) {
    unassignRepresentation(file, relatedObject, representation);
    removeRepresentation(file, representation);
  }
  for (const representationMap of relatingType.RepresentationMaps) {
    representation = representationMap.MappedRepresentation;
    const mappedRepresentation = mapRepresentation(file, representation);
    assignRepresentation(file, relatedObject, mappedRepresentation);
  }
}
