// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/map_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function mapRepresentation(file: ifcopenshell.File, representation: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(representation);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(representation: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    this.representation = representation;
    const mappingSource = this.getMappingSource();
    const zero = this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]);
    const xAxis = this.file.create("IfcDirection", [[1.0, 0.0, 0.0]]);
    const yAxis = this.file.create("IfcDirection", [[0.0, 1.0, 0.0]]);
    const zAxis = this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]);
    const mappingTarget = this.file.create("IfcCartesianTransformationOperator3D", [xAxis, yAxis, zero, 1, zAxis]);
    const mappedItem = this.file.create("IfcMappedItem", [mappingSource, mappingTarget]);
    return this.file.create("IfcShapeRepresentation", { ...({ "ContextOfItems": representation.ContextOfItems, "RepresentationIdentifier": representation.RepresentationIdentifier, "RepresentationType": "MappedRepresentation", "Items": [mappedItem] }) });
  }

  getMappingSource(): ifcopenshell.EntityInstance {
    for (const inverse of this.file.getInverse(this.representation)) {
      if (inverse.isA("IfcRepresentationMap")) {
        return inverse;
      }
    }
    const zero = this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]);
    const xAxis = this.file.create("IfcDirection", [[1.0, 0.0, 0.0]]);
    const zAxis = this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]);
    const mappingOrigin = this.file.create("IfcAxis2Placement3D", [zero, zAxis, xAxis]);
    return this.file.create("IfcRepresentationMap", { MappingOrigin: mappingOrigin, MappedRepresentation: this.representation });
  }

}
