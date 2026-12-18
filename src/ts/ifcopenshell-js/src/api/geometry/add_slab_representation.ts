// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_slab_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_data from "../../util/data.js";
import * as util_element from "../../util/element.js";
import * as util_unit from "../../util/unit.js";

export function addSlabRepresentation(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, options: { depth?: number; directionSense?: string; offset?: number; xAngle?: number; clippings?: Array<util_data.Clipping | ifcopenshell.EntityInstance> | null; polyline?: Array<[number, number]> | null; } = {}): ifcopenshell.EntityInstance {
  let { depth = 0.2, directionSense = "POSITIVE", offset = 0.0, xAngle = 0.0, clippings = null, polyline = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(context, depth, directionSense, offset, xAngle, ((clippings != null) ? clippings : []), polyline);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(context: ifcopenshell.EntityInstance, depth: number, directionSense: string, offset: number, xAngle: number, clippings: Array<util_data.Clipping | ifcopenshell.EntityInstance>, polyline: Array<[number, number]> | null): ifcopenshell.EntityInstance {
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    this.clippings = clippings;
    this.depth = depth;
    this.direction_sense = directionSense;
    this.offset = offset;
    this.x_angle = xAngle;
    this.polyline = polyline;
    return this.file.create("IfcShapeRepresentation", [context, context.ContextIdentifier, (this.clippings.length > 0 ? "Clipping" : "SweptSolid"), [this.createItem()]]);
  }

  createItem(): ifcopenshell.EntityInstance {
    let curve: any, directionRatios: any;
    const size = this.convertSiToUnit(1);
    let points = [[0.0, 0.0], [size, 0.0], [size, size], [0.0, size], [0.0, 0.0]];
    if (this.polyline?.length > 0) {
      points = this.polyline.map((p: any) => ([this.convertSiToUnit(p[0]), this.convertSiToUnit((p[1] * Math.abs((1 / Math.cos(this.x_angle)))))]));
    }
    if ((this.file.schema() === "IFC2X3")) {
      curve = this.file.create("IfcPolyline", [points.map((p: any) => (this.file.create("IfcCartesianPoint", [p])))]);
    } else {
      curve = this.file.create("IfcIndexedPolyCurve", [this.file.create("IfcCartesianPointList2D", [points])]);
    }
    if (this.x_angle) {
      directionRatios = [0.0, Math.sin(this.x_angle), Math.cos(this.x_angle)];
    } else {
      directionRatios = [0.0, 0.0, 1.0];
    }
    const offsetDirection = directionRatios;
    let extrusionDirection = this.file.create("IfcDirection", [directionRatios]);
    if ((this.direction_sense === "NEGATIVE")) {
      directionRatios = (Array.from<any>(Array.from<any>(directionRatios).map((n: any) => ((-n)))) as any);
      extrusionDirection = this.file.create("IfcDirection", [directionRatios]);
    }
    const perpendicularOffset = (this.convertSiToUnit(this.offset) * Math.abs((1 / Math.cos(this.x_angle))));
    const perpendicularDepth = (this.convertSiToUnit(this.depth) * Math.abs((1 / Math.cos(this.x_angle))));
    let position = null;
    if (((this.file.schema() === "IFC2X3") || (this.offset !== 0))) {
      const positionVector = [(offsetDirection[0] * perpendicularOffset), (offsetDirection[1] * perpendicularOffset), (offsetDirection[2] * perpendicularOffset)];
      position = this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [positionVector]), this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]), this.file.create("IfcDirection", [[1.0, 0.0, 0.0]])]);
    }
    const extrusion = this.file.create("IfcExtrudedAreaSolid", [this.file.create("IfcArbitraryClosedProfileDef", ["AREA", null, curve]), position, extrusionDirection, perpendicularDepth]);
    if (this.clippings.length > 0) {
      return this.applyClippings(extrusion);
    }
    return extrusion;
  }

  applyClippings(firstOperand: any): ifcopenshell.EntityInstance {
    while (this.clippings.length > 0) {
      const clipping = this.clippings.pop();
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
