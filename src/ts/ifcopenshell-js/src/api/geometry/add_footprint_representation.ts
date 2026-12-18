// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_footprint_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addFootprintRepresentation(file: any, context: ifcopenshell.EntityInstance, curves: Array<ifcopenshell.EntityInstance>): ifcopenshell.EntityInstance {
  return file.create("IfcShapeRepresentation", [context, context.ContextIdentifier, "GeometricCurveSet", [file.create("IfcGeometricCurveSet", [curves])]]);
}
