// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/add_arbitrary_profile_with_voids.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export function addArbitraryProfileWithVoids(file: ifcopenshell.File, outerProfile: Array<any> | np.NDArray, innerProfiles: Array<Array<any> | np.NDArray>, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(util_shape_builder.V(outerProfile), innerProfiles.map((p: any) => (util_shape_builder.V(p))), name);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(outerProfile: np.NDArray, innerProfiles: Array<np.NDArray>, name: string): any {
    let ifcPoints: any, innerCurves: any, innerPoint: any, innerPoints: any, outerCurve: any;
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    const outerPoints = this.convertSiToUnit(outerProfile);
    innerPoints = [];
    for (const innerProfile of innerProfiles) {
      innerPoints.push(this.convertSiToUnit(innerProfile));
    }
    innerCurves = [];
    if ((this.file.schema() === "IFC2X3")) {
      outerCurve = this.file.create("IfcPolyline", [Array.from<any>(outerPoints).map((p: any) => (this.file.create("IfcCartesianPoint", [util_shape_builder.ifcSafeVectorType(p)])))]);
      for (innerPoint of innerPoints) {
        innerCurves.push(this.file.create("IfcPolyline", [Array.from<any>(innerPoint).map((p: any) => (this.file.create("IfcCartesianPoint", [util_shape_builder.ifcSafeVectorType(p)])))]));
      }
    } else {
      outerCurve = this.file.create("IfcIndexedPolyCurve", [this.file.create("IfcCartesianPointList3D", [util_shape_builder.ifcSafeVectorType(outerPoints)])]);
      for (innerPoint of innerPoints) {
        const dimensions = innerPoint.shape[1];
        if ((dimensions === 2)) {
          ifcPoints = this.file.create("IfcCartesianPointList2D", [util_shape_builder.ifcSafeVectorType(innerPoint)]);
        } else if ((dimensions === 3)) {
          ifcPoints = this.file.create("IfcCartesianPointList3D", [util_shape_builder.ifcSafeVectorType(innerPoint)]);
        } else {
          if (!(false)) throw new Error(`Invalid dimensions: ${dimensions}.`);
        }
        innerCurves.push(this.file.create("IfcIndexedPolyCurve", [ifcPoints]));
      }
    }
    return this.file.create("IfcArbitraryProfileDefWithVoids", ["AREA", name, outerCurve, innerCurves]);
  }

  convertSiToUnit(co: np.NDArray): np.NDArray {
    return np.divide(co, this.unit_scale);
  }

}
