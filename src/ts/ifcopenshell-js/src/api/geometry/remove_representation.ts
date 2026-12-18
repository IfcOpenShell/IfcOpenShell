// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/remove_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function removeRepresentation(file: ifcopenshell.File, representation: ifcopenshell.EntityInstance, options: { shouldKeepNamedProfiles?: boolean; } = {}): void {
  let { shouldKeepNamedProfiles = true, } = options;
  let colours: any, element: any, item: any, namedProfiles: any, presentationLayerAssignmentsItems: any, presentationLayerAssignmentsReps: any, s: any, textures: any;
  const isIfc2x3 = (file.schema() === "IFC2X3");
  const styledItems = new Set<any>();
  presentationLayerAssignmentsItems = new Set<any>();
  presentationLayerAssignmentsReps = new Set<any>();
  textures = new Set<any>();
  colours = new Set<any>();
  namedProfiles = new Set<any>();
  for (const subelement of file.traverse(representation, -1)) {
    if (subelement.isA("IfcRepresentationItem")) {
      (subelement.StyledByItem ?? []).map((s: any) => (styledItems.add(s)));
      for (s of (!(isIfc2x3) ? subelement.LayerAssignment : subelement.LayerAssignments)) {
        presentationLayerAssignmentsItems.add(s);
      }
      if (subelement.isA("IfcTessellatedFaceSet")) {
        subelement.HasTextures.forEach((v: any) => textures.add(v));
        subelement.HasColours.forEach((v: any) => colours.add(v));
      }
    } else if (subelement.isA("IfcRepresentation")) {
      for (const layer of subelement.LayerAssignments) {
        presentationLayerAssignmentsReps.add(layer);
      }
    } else if ((subelement.isA("IfcProfileDef") && subelement.ProfileName)) {
      namedProfiles.add(subelement);
    }
  }
  let doNotDelete = new Set<any>(file.byType("IfcGeometricRepresentationContext"));
  if (shouldKeepNamedProfiles) {
    Array.from<any>(namedProfiles).forEach((v: any) => doNotDelete.add(v));
  }
  const alsoConsider = Array.from<any>(presentationLayerAssignmentsReps);
  alsoConsider.push(...(((other: Set<any>) => new Set<any>([...presentationLayerAssignmentsItems].filter((v: any) => !other.has(v))))(new Set<any>(presentationLayerAssignmentsReps)) as any));
  alsoConsider.push(...(styledItems as any));
  alsoConsider.push(...(textures as any));
  util_element.removeDeep2(file, representation, { alsoConsider, doNotDelete });
  for (const texture of textures) {
    util_element.removeDeep2(file, texture);
  }
  for (const colour of colours) {
    util_element.removeDeep2(file, colour);
  }
  const toDelete = (((file.toDelete?.size ?? 0) > 0) ? file.toDelete : new Set<any>());
  for (element of styledItems) {
    item = element.Item;
    if ((!(item) || toDelete.has(item))) {
      file.remove(element);
    }
  }
  const presentationLayerAssignments = new Set<any>([...presentationLayerAssignmentsReps, ...presentationLayerAssignmentsItems]);
  for (element of presentationLayerAssignments) {
    if (Array.from<any>(Array.from<any>(element.AssignedItems).map((item: any) => (toDelete.has(item)))).every(Boolean)) {
      file.remove(element);
    }
  }
}
