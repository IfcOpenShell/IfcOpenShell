// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_axis_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_unit from "../../util/unit.js";

export type COORD = [number, number] | [number, number, number];

export function addAxisRepresentation(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, axis: [COORD, COORD]): ifcopenshell.EntityInstance {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(context, axis);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  unit_scale!: number;
  execute(context: ifcopenshell.EntityInstance, axis: [COORD, COORD]): ifcopenshell.EntityInstance {
    let curve: any;
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    const is2d = (axis[0].length === 2);
    const points = axis.map((p: any) => (this.convertSiToUnit(p)));
    if ((this.file.schema() === "IFC2X3")) {
      curve = this.file.create("IfcPolyline", [points.map((p: any) => (this.file.create("IfcCartesianPoint", [p])))]);
    } else if (is2d) {
      curve = this.file.create("IfcIndexedPolyCurve", [this.file.create("IfcCartesianPointList2D", [points]), null, false]);
    } else {
      curve = this.file.create("IfcIndexedPolyCurve", [this.file.create("IfcCartesianPointList3D", [points]), null, false]);
    }
    return this.file.create("IfcShapeRepresentation", [context, context.ContextIdentifier, (is2d ? "Curve2D" : "Curve3D"), [curve]]);
  }

  convertSiToUnit(co: COORD): Array<number> {
    return co.map((o: any) => ((o / this.unit_scale)));
  }

}
