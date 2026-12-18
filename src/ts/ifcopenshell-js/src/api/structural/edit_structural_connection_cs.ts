// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_connection_cs.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";

export function editStructuralConnectionCs(file: ifcopenshell.File, structuralItem: ifcopenshell.EntityInstance, options: { axis?: Array<number> | any | np.NDArray; refDirection?: Array<number> | any | np.NDArray; } = {}): void {
  let { axis = [0.0, 0.0, 1.0], refDirection = [1.0, 0.0, 0.0], } = options;
  let ccs: any, currentAxis: any, prevRefDirection: any;
  if ((structuralItem.ConditionCoordinateSystem == null)) {
    const point = file.create("IfcCartesianPoint", [_getReferencePoint(structuralItem)]);
    ccs = file.create("IfcAxis2Placement3D", [point, null, null]);
    structuralItem.ConditionCoordinateSystem = ccs;
  }
  ccs = structuralItem.ConditionCoordinateSystem;
  if (((currentAxis = ccs.Axis) && (file.getTotalInverses(currentAxis) === 1))) {
    file.remove(currentAxis);
  }
  ccs.Axis = file.create("IfcDirection", [util_shape_builder.ifcSafeVectorType(axis)]);
  if (((prevRefDirection = ccs.RefDirection) && (file.getTotalInverses(prevRefDirection) === 1))) {
    file.remove(prevRefDirection);
  }
  ccs.RefDirection = file.create("IfcDirection", [util_shape_builder.ifcSafeVectorType(refDirection)]);
}

export function _getReferencePoint(structuralItem: ifcopenshell.EntityInstance): [number, number, number] {
  for (const representation of (structuralItem.Representation ? structuralItem.Representation.Representations : [])) {
    if (!(representation.isA("IfcTopologyRepresentation"))) {
      continue;
    }
    for (const item of representation.Items) {
      if ((item.isA("IfcVertexPoint") && item.VertexGeometry.isA("IfcCartesianPoint"))) {
        const coordinates = (Array.from<any>(Array.from<any>(item.VertexGeometry.Coordinates).map((c: any) => (Number(c)))) as any);
        return [...coordinates, ...[0.0, 0.0, 0.0]].slice(0, 3) as any;
      }
    }
  }
  return [0.0, 0.0, 0.0];
}
