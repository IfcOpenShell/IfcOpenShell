// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_profile_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as geom from "../../geom/index.js";
import * as util_data from "../../util/data.js";
import * as util_element from "../../util/element.js";
import * as util_shape from "../../util/shape.js";
import * as util_unit from "../../util/unit.js";

export type VECTOR_3D = [number, number, number];

export type CardinalPointNumeric = 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19;

export type CardinalPointString = "bottom left" | "bottom centre" | "bottom right" | "mid-depth left" | "mid-depth centre" | "mid-depth right" | "top left" | "top centre" | "top right" | "geometric centroid" | "bottom in line with the geometric centroid" | "left in line with the geometric centroid" | "right in line with the geometric centroid" | "top in line with the geometric centroid" | "shear centre" | "bottom in line with the shear centre" | "left in line with the shear centre" | "right in line with the shear centre" | "top in line with the shear centre";

export const CARDINAL_POINT_VALUES: Array<CardinalPointString> = ["bottom left", "bottom centre", "bottom right", "mid-depth left", "mid-depth centre", "mid-depth right", "top left", "top centre", "top right", "geometric centroid", "bottom in line with the geometric centroid", "left in line with the geometric centroid", "right in line with the geometric centroid", "top in line with the geometric centroid", "shear centre", "bottom in line with the shear centre", "left in line with the shear centre", "right in line with the shear centre", "top in line with the shear centre"];

export type CardinalPoint = CardinalPointNumeric | CardinalPointString;

export function addProfileRepresentation(file: ifcopenshell.File, context: ifcopenshell.EntityInstance, profile: ifcopenshell.EntityInstance, options: { depth?: number; cardinalPoint?: CardinalPoint | null; clippings?: Array<util_data.Clipping | { [key: string]: any }> | null; placementZxAxes?: [VECTOR_3D | null, VECTOR_3D | null]; } = {}): ifcopenshell.EntityInstance {
  let { depth = 1.0, cardinalPoint = 5, clippings = null, placementZxAxes = [null, null], } = options;
  const usecase = new Usecase();
  usecase.file = file;
  clippings = ((clippings != null) ? clippings : []);
  return usecase.execute(context, profile, depth, cardinalPoint, clippings, placementZxAxes);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  clippings!: Array<ifcopenshell.EntityInstance | util_data.Clipping>;
  execute(context: ifcopenshell.EntityInstance, profile: ifcopenshell.EntityInstance, depth: number, cardinalPoint: any, clippings: Array<util_data.Clipping | { [key: string]: any }>, placementZxAxes: [VECTOR_3D | null, VECTOR_3D | null]): ifcopenshell.EntityInstance {
    if (((typeof cardinalPoint === "number" && Number.isInteger(cardinalPoint)))) {
      cardinalPoint = CARDINAL_POINT_VALUES[(cardinalPoint - 1)];
    }
    this.cardinal_point = cardinalPoint;
    this.profile = profile;
    this.clippings = clippings.map((c: any) => (util_data.Clipping.parse(c)));
    this.depth = depth;
    this.placement_zx_axes = placementZxAxes;
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    return this.file.create("IfcShapeRepresentation", [context, context.ContextIdentifier, (this.clippings.length > 0 ? "Clipping" : "SweptSolid"), [this.createItem()]]);
  }

  createItem(): ifcopenshell.EntityInstance {
    const point = this.getPoint();
    const placement = this.file.create("IfcAxis2Placement3D", [point, this.file.create("IfcDirection", [((t: any) => ((t?.length ?? 0) > 0) ? t : [0.0, 0.0, 1.0])(this.placement_zx_axes[0])]), this.file.create("IfcDirection", [((t: any) => ((t?.length ?? 0) > 0) ? t : [1.0, 0.0, 0.0])(this.placement_zx_axes[1])])]);
    const extrusion = this.file.create("IfcExtrudedAreaSolid", [this.profile, placement, this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]), this.convertSiToUnit(this.depth)]);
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

  getPoint(): ifcopenshell.EntityInstance {
    if (!(this.cardinal_point)) {
      return this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]);
    } else if ((this.cardinal_point === "bottom left")) {
      return this.file.create("IfcCartesianPoint", [[((-this.getX()) / 2), (this.getY() / 2), 0.0]]);
    } else if ((this.cardinal_point === "bottom centre")) {
      return this.file.create("IfcCartesianPoint", [[0.0, (this.getY() / 2), 0.0]]);
    } else if ((this.cardinal_point === "bottom right")) {
      return this.file.create("IfcCartesianPoint", [[(this.getX() / 2), (this.getY() / 2), 0.0]]);
    } else if ((this.cardinal_point === "mid-depth left")) {
      return this.file.create("IfcCartesianPoint", [[((-this.getX()) / 2), 0.0, 0.0]]);
    } else if ((this.cardinal_point === "mid-depth centre")) {
      return this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]);
    } else if ((this.cardinal_point === "mid-depth right")) {
      return this.file.create("IfcCartesianPoint", [[(this.getX() / 2), 0.0, 0.0]]);
    } else if ((this.cardinal_point === "top left")) {
      return this.file.create("IfcCartesianPoint", [[((-this.getX()) / 2), ((-this.getY()) / 2), 0.0]]);
    } else if ((this.cardinal_point === "top centre")) {
      return this.file.create("IfcCartesianPoint", [[0.0, ((-this.getY()) / 2), 0.0]]);
    } else if ((this.cardinal_point === "top right")) {
      return this.file.create("IfcCartesianPoint", [[(this.getX() / 2), ((-this.getY()) / 2), 0.0]]);
    }
    return this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]);
  }

  getX(): number {
    if (this.profile.isA("IfcAsymmetricIShapeProfileDef")) {
      return this.profile.OverallWidth;
    } else if (this.profile.isA("IfcCShapeProfileDef")) {
      return this.profile.Width;
    } else if (this.profile.isA("IfcCircleProfileDef")) {
      return (this.profile.Radius * 2);
    } else if (this.profile.isA("IfcEllipseProfileDef")) {
      return (this.profile.SemiAxis1 * 2);
    } else if (this.profile.isA("IfcIShapeProfileDef")) {
      return this.profile.OverallWidth;
    } else if (this.profile.isA("IfcLShapeProfileDef")) {
      return this.profile.Width;
    } else if (this.profile.isA("IfcRectangleProfileDef")) {
      return this.profile.XDim;
    } else if (this.profile.isA("IfcTShapeProfileDef")) {
      return this.profile.FlangeWidth;
    } else if (this.profile.isA("IfcUShapeProfileDef")) {
      return this.profile.FlangeWidth;
    } else if (this.profile.isA("IfcZShapeProfileDef")) {
      return ((this.profile.FlangeWidth * 2) - this.profile.WebThickness);
    } else {
      const settings = new geom.Settings();
      settings.set("dimensionality", geom.Dimensionality.CURVES_SURFACES_AND_SOLIDS);
      const shape = (geom.createShape(settings, this.profile) as any);
      return this.convertSiToUnit(util_shape.getX(shape));
    }
    return 0.0;
  }

  getY(): number {
    if (this.profile.isA("IfcAsymmetricIShapeProfileDef")) {
      return this.profile.OverallDepth;
    } else if (this.profile.isA("IfcCShapeProfileDef")) {
      return this.profile.Depth;
    } else if (this.profile.isA("IfcCircleProfileDef")) {
      return (this.profile.Radius * 2);
    } else if (this.profile.isA("IfcEllipseProfileDef")) {
      return (this.profile.SemiAxis2 * 2);
    } else if (this.profile.isA("IfcIShapeProfileDef")) {
      return this.profile.OverallDepth;
    } else if (this.profile.isA("IfcLShapeProfileDef")) {
      return this.profile.Depth;
    } else if (this.profile.isA("IfcRectangleProfileDef")) {
      return this.profile.YDim;
    } else if (this.profile.isA("IfcTShapeProfileDef")) {
      return this.profile.Depth;
    } else if (this.profile.isA("IfcUShapeProfileDef")) {
      return this.profile.Depth;
    } else if (this.profile.isA("IfcZShapeProfileDef")) {
      return this.profile.Depth;
    } else {
      const settings = new geom.Settings();
      settings.set("dimensionality", geom.Dimensionality.CURVES_SURFACES_AND_SOLIDS);
      const shape = (geom.createShape(settings, this.profile) as any);
      return this.convertSiToUnit(util_shape.getY(shape));
    }
    return 0.0;
  }

}
