// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/unassign_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_remove_representation from "../../api/geometry/remove_representation.js";
import * as util_element from "../../util/element.js";

export function unassignRepresentation(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(product, representation); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
    if (product.isA("IfcProduct")) {
      this.unassignProductRepresentation(product, representation);
    } else if (product.isA("IfcTypeProduct")) {
      this.unassignTypeRepresentation(product, representation);
    }
  }

  unassignProductRepresentation(product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
    let productDef: any;
    if (!((productDef = product.Representation))) {
      return null;
    }
    const representations = Array.from<any>((productDef.Representations ?? []));
    if (!representations.includes(representation)) {
      return null;
    }
    ((list: any[], i: number) => { if (i < 0) throw new Error("list.remove(x): x not in list"); list.splice(i, 1); })(representations, representations.indexOf(representation));
    if (!(representations.length > 0)) {
      this.processShapeAspects(productDef);
      this.file.remove(productDef);
    } else {
      productDef.Representations = representations;
    }
  }

  unassignTypeRepresentation(product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
    let matchingRepresentationMap = null;
    for (const representationMap of (product.RepresentationMaps ?? [])) {
      if ((representationMap.MappedRepresentation === representation)) {
        matchingRepresentationMap = representationMap;
        break;
      }
    }
    if (matchingRepresentationMap) {
      this.unassignProductsUsingMappedRepresentation(matchingRepresentationMap);
      product.RepresentationMaps = ((t: any) => ((t?.length ?? 0) > 0) ? t : null)(product.RepresentationMaps.filter((rm: any) => (rm !== matchingRepresentationMap)));
      this.processShapeAspects(matchingRepresentationMap);
      this.removeRepresentationMapOnly(matchingRepresentationMap);
    }
  }

  processShapeAspects(productRepresentation: ifcopenshell.EntityInstance): void {
    let shapeAspects: any;
    if (((this.file.schema() === "IFC2X3") && productRepresentation.isA("IfcRepresentationMap"))) {
      shapeAspects = this.file.byType("IfcShapeAspect").filter((a: any) => (a.PartOfProductDefinitionShape === productRepresentation));
    } else {
      shapeAspects = productRepresentation.HasShapeAspects;
    }
    for (const shapeAspect of shapeAspects) {
      const representations = shapeAspect.ShapeRepresentations;
      this.file.remove(shapeAspect);
      for (const rep of representations) {
        api_geometry_remove_representation.removeRepresentation(this.file, rep);
      }
    }
  }

  removeRepresentationMapOnly(representationMap: ifcopenshell.EntityInstance): void {
    representationMap.MappedRepresentation = this.file.create("IfcShapeRepresentation");
    util_element.removeDeep2(this.file, representationMap);
  }

  unassignProductsUsingMappedRepresentation(representationMap: ifcopenshell.EntityInstance): void {
    let justRepresentations: any, mappedRepresentations: any;
    mappedRepresentations = [];
    justRepresentations = [];
    for (const mapUsage of (representationMap.MapUsage ?? [])) {
      for (const inverse of this.file.getInverse(mapUsage)) {
        if (!(inverse.isA("IfcShapeRepresentation"))) {
          continue;
        }
        for (const definition of (inverse.OfProductRepresentation ?? [])) {
          for (const product of (definition.ShapeOfProduct ?? [])) {
            mappedRepresentations.push(({ "product": product, "representation": inverse }));
            justRepresentations.push(inverse);
          }
        }
      }
    }
    for (const item of mappedRepresentations) {
      this.unassignProductRepresentation(item["product"], item["representation"]);
    }
    for (const representation of justRepresentations) {
      api_geometry_remove_representation.removeRepresentation(this.file, representation);
    }
  }

}
