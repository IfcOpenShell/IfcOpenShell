// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_shape_aspect.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addShapeAspect(file: ifcopenshell.File, name: string, items: Array<ifcopenshell.EntityInstance>, representation: ifcopenshell.EntityInstance, partOfProduct: ifcopenshell.EntityInstance, options: { description?: string; } = {}): ifcopenshell.EntityInstance {
  let { description = null, } = options;
  let aspectRep: any, newItems: any;
  let result = null;
  const itemsSet = new Set<any>(items);
  for (const aspect of (partOfProduct.HasShapeAspects ?? [])) {
    if ((aspect.Name === name)) {
      for (aspectRep of aspect.ShapeRepresentations) {
        if ((aspectRep.ContextOfItems === representation.ContextOfItems)) {
          aspect.Description = description;
          aspectRep.Items = (Array.from<any>(new Set<any>([...new Set<any>(aspectRep.Items), ...itemsSet])) as any);
          result = aspect;
        }
      }
      if (!(result)) {
        aspectRep = file.create("IfcShapeRepresentation", { ContextOfItems: representation.ContextOfItems, RepresentationIdentifier: representation.RepresentationIdentifier, RepresentationType: representation.RepresentationType, Items: items });
        aspect.ShapeRepresentations = [...(aspect.ShapeRepresentations ?? []), ...[aspectRep]];
        result = aspect;
      }
    } else {
      for (aspectRep of aspect.ShapeRepresentations) {
        if ((aspectRep.ContextOfItems !== representation.ContextOfItems)) {
          continue;
        }
        if ((((other: Set<any>) => new Set<any>([...new Set<any>(aspectRep.Items)].filter((v: any) => other.has(v))))(new Set<any>(itemsSet))?.size ?? 0) > 0) {
          if (((newItems = ((other: Set<any>) => new Set<any>([...new Set<any>(aspectRep.Items)].filter((v: any) => !other.has(v))))(new Set<any>(itemsSet)))?.size ?? 0) > 0) {
            aspectRep.Items = (Array.from<any>(newItems) as any);
          } else {
            file.remove(aspectRep);
          }
        }
      }
      if (!(aspect.ShapeRepresentations.length > 0)) {
        file.remove(aspect);
      }
    }
  }
  if (result) {
    return result;
  }
  aspectRep = file.create("IfcShapeRepresentation", { ContextOfItems: representation.ContextOfItems, RepresentationIdentifier: representation.RepresentationIdentifier, RepresentationType: representation.RepresentationType, Items: items });
  return file.create("IfcShapeAspect", [[aspectRep], name, description, true, partOfProduct]);
}
