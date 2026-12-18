// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/assign_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_map_representation from "../../api/geometry/map_representation.js";
import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function assignRepresentation(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(product, representation); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
    let maps: any, material: any, types: any;
    if (product.isA("IfcProduct")) {
      const productType = util_element.getType(product);
      if ((productType && productType.RepresentationMaps?.length > 0 && (representation.RepresentationType !== "MappedRepresentation") && !(((material = util_element.getMaterial(productType)) && ["IfcMaterialProfileSet", "IfcMaterialLayerSet"].includes(material.isA()))))) {
        product = productType;
      }
    }
    if (product.isA("IfcProduct")) {
      this.assignProductRepresentation(product, representation);
    } else if (product.isA("IfcTypeProduct")) {
      if (product.RepresentationMaps?.length > 0) {
        maps = Array.from<any>(product.RepresentationMaps);
      } else {
        maps = [];
      }
      this.zero = this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]);
      this.x_axis = this.file.create("IfcDirection", [[1.0, 0.0, 0.0]]);
      this.z_axis = this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]);
      maps.push(this.file.create("IfcRepresentationMap", { ...({ "MappingOrigin": this.file.create("IfcAxis2Placement3D", [this.zero, this.z_axis, this.x_axis]), "MappedRepresentation": representation }) }));
      product.RepresentationMaps = maps;
      if ((this.file.schema() === "IFC2X3")) {
        types = product.ObjectTypeOf;
      } else {
        types = product.Types;
      }
      if (types.length > 0) {
        for (const element of types[0].RelatedObjects) {
          const mappedRepresentation = api_geometry_map_representation.mapRepresentation(this.file, representation);
          this.assignProductRepresentation(element, mappedRepresentation);
        }
      }
    }
    api_owner_update_owner_history.updateOwnerHistory(this.file, product);
  }

  assignProductRepresentation(product: ifcopenshell.EntityInstance, representation: ifcopenshell.EntityInstance): void {
    let definition = product.Representation;
    if (!(definition)) {
      definition = this.file.create("IfcProductDefinitionShape");
      product.Representation = definition;
    }
    const representations = (definition.Representations?.length > 0 ? Array.from<any>(definition.Representations) : []);
    representations.push(representation);
    definition.Representations = representations;
  }

}
