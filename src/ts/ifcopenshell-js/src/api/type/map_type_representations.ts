// Transpiled from src/ifcopenshell-python/ifcopenshell/api/type/map_type_representations.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_assign_representation from "../../api/geometry/assign_representation.js";
import * as api_geometry_map_representation from "../../api/geometry/map_representation.js";
import * as api_geometry_remove_representation from "../../api/geometry/remove_representation.js";
import * as api_geometry_unassign_representation from "../../api/geometry/unassign_representation.js";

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
    api_geometry_unassign_representation.unassignRepresentation(file, relatedObject, representation);
    api_geometry_remove_representation.removeRepresentation(file, representation);
  }
  for (const representationMap of relatingType.RepresentationMaps) {
    representation = representationMap.MappedRepresentation;
    const mappedRepresentation = api_geometry_map_representation.mapRepresentation(file, representation);
    api_geometry_assign_representation.assignRepresentation(file, relatedObject, mappedRepresentation);
  }
}
