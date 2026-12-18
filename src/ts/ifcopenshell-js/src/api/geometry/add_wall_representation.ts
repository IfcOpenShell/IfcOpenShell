// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_wall_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_data from "../../util/data.js";
import * as util_element from "../../util/element.js";
import * as util_unit from "../../util/unit.js";

export function addWallRepresentation(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, options: { length?: number; height?: number; directionSense?: string; offset?: number; thickness?: number; xAngle?: number; clippings?: Array<util_data.Clipping | { [key: string]: any }> | null; booleans?: Array<ifcopenshell.EntityInstance> | null; } = {}): ifcopenshell.EntityInstance {
  let { length = 1.0, height = 3.0, directionSense = "POSITIVE", offset = 0.0, thickness = 0.2, xAngle = 0.0, clippings = null, booleans = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(context, length, height, directionSense, offset, thickness, xAngle, ((clippings != null) ? clippings : []), ((booleans != null) ? booleans : []));
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  unit_scale!: number;
  execute(context: ifcopenshell.EntityInstance, length: number, height: number, directionSense: string, offset: number, thickness: number, xAngle: number, clippings: Array<util_data.Clipping | { [key: string]: any }>, booleans: Array<ifcopenshell.EntityInstance>): ifcopenshell.EntityInstance {
    let curve: any, extrusionDirection: any;
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    const parsedClippings = clippings.map((c: any) => (util_data.Clipping.parse(c)));
    length = this.convertSiToUnit(length);
    thickness = this.convertSiToUnit(thickness);
    thickness *= (1 / Math.cos(xAngle));
    if ((directionSense === "NEGATIVE")) {
      thickness *= (-1);
    }
    const points = [[0.0, 0.0], [0.0, thickness], [length, thickness], [length, 0.0], [0.0, 0.0]];
    if ((this.file.schema() === "IFC2X3")) {
      curve = this.file.create("IfcPolyline", [points.map((p: any) => (this.file.create("IfcCartesianPoint", [p])))]);
    } else {
      curve = this.file.create("IfcIndexedPolyCurve", [this.file.create("IfcCartesianPointList2D", [points]), null, false]);
    }
    if (xAngle) {
      extrusionDirection = this.file.create("IfcDirection", [[0.0, Math.sin(xAngle), Math.cos(xAngle)]]);
    } else {
      extrusionDirection = this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]);
    }
    let extrusion = this.file.create("IfcExtrudedAreaSolid", [this.file.create("IfcArbitraryClosedProfileDef", ["AREA", null, curve]), this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[0.0, this.convertSiToUnit(offset), 0.0]]), this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]), this.file.create("IfcDirection", [[1.0, 0.0, 0.0]])]), extrusionDirection, (this.convertSiToUnit(height) * Math.abs((1 / Math.cos(xAngle))))]);
    if (booleans.length > 0) {
      extrusion = this.applyBooleans(extrusion, booleans);
    }
    if (parsedClippings.length > 0) {
      extrusion = this.applyClippings(extrusion, parsedClippings);
    }
    return this.file.create("IfcShapeRepresentation", [context, context.ContextIdentifier, (((parsedClippings.length > 0) ? parsedClippings : booleans).length > 0 ? "Clipping" : "SweptSolid"), [extrusion]]);
  }

  applyBooleans(firstOperand: any, booleans: Array<ifcopenshell.EntityInstance>): ifcopenshell.EntityInstance {
    for (const boolean of Array.from<any>(booleans).reverse()) {
      boolean.FirstOperand = firstOperand;
      firstOperand = boolean;
    }
    return firstOperand;
  }

  applyClippings(firstOperand: any, clippings: Array<ifcopenshell.EntityInstance | util_data.Clipping>): ifcopenshell.EntityInstance {
    for (const clipping of Array.from<any>(clippings).reverse()) {
      if ((clipping instanceof ifcopenshell.EntityInstance)) {
        const new_ = util_element.copy(this.file, clipping);
        new_.FirstOperand = firstOperand;
        firstOperand = new_;
      } else {
        firstOperand = clipping.apply(this.file, firstOperand, this.unit_scale);
      }
    }
    return firstOperand;
  }

  convertSiToUnit(co: number): number {
    return (co / this.unit_scale);
  }

}
